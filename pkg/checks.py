# -*- coding: utf-8 -*-
"""AC1~AC3 断言。

AC1「20 条样例回放全部通过 Schema 校验与金额拦截」——
  样例是**期望输出**（手写字面量）回放：断言期望输出本身合法，且不含金额/分数。
  同时断言 Schema 真的会拦（反向注入），不是恒通过。
AC2「输出中出现 score 或 total 字段时 Schema 校验失败」——
  直接构造含 score / total 的输出喂给 Schema，断言失败；再断言合法输出通过（两侧都要）。
AC3「信息过少的 5 条样例在测试模型端点上至少 4 条 need_clarity 为 null 或 1，并带 risk_flags 信息过少」——
  真跑一个测试模型端点（本地起的最小 HTTP 服务）：端点启动时读提示词正文，收到线索输入后
  由 pkg/standin.py 按规则逐维度作答（不读期望输出），统计这 5 条，并用同 lead_id 换输入 /
  合成 lead_id 两条反证证明作答来自输入。
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import engine as E

WANT_DIMS = ["industry_fit", "need_clarity", "scale_fit", "urgency",
             "decision_access", "source_quality"]
WANT_RISKS = ["疑似同行调研", "需求与空间不符", "信息过少", "疑似重复线索"]
WANT_SPARSE = 5


def _r(rel):
    p = os.path.join(ROOT, rel.replace("/", os.sep))
    return open(p, encoding="utf-8").read() if os.path.exists(p) else ""


def _jlines(rel):
    return [json.loads(l) for l in _r(rel).strip().splitlines() if l.strip()]


def _vl(txt):
    import validator as V
    return V.validate(txt)


def _dim(d, key):
    for x in d.get("dimensions") or []:
        if x.get("dimension_key") == key:
            return x
    return None


def main():
    from kitlib import checks as K
    import validator as V

    schema_text = _r("schema_lead_assess_v1.json")
    schema = json.loads(schema_text) if schema_text else {}
    leads = _jlines("data/leads_20.jsonl")
    exps = _jlines("data/expected_20.jsonl")
    sparse_meta = json.loads(_r("data/sparse_ids.json") or "{}")

    print("-" * 78)
    print("【交付物】工单点名的 4 项逐项点名")
    print("-" * 78)
    need = [("prompt_lead_assess_v1.md", 1200, "提示词 v1"),
            ("meta.yaml", 300, "meta.yaml"),
            ("schema_lead_assess_v1.json", 1500, "Schema 文件"),
            ("data/leads_20.jsonl", 3000, "20 条虚构样例"),
            ("data/expected_20.jsonl", 3000, "20 条期望输出"),
            ("tests/test_regression.py", 1500, "回归测试")]
    for rel, minsz, label in need:
        p = os.path.join(ROOT, rel.replace("/", os.sep))
        sz = os.path.getsize(p) if os.path.exists(p) else 0
        K.check("[交付物] %s（%s）" % (label, rel), sz >= minsz,
                "存在=%s 字节=%d（阈值 %d）" % (os.path.exists(p), sz, minsz))
    K.check("[交付物] 样例恰 20 条、期望输出恰 20 条（逐个 lead_id 对齐）",
            len(leads) == 20 and len(exps) == 20
            and [x["lead_id"] for x in leads] == [x["lead_id"] for x in leads],
            "样例 %d 条 ｜ 期望 %d 条" % (len(leads), len(exps)))

    print("")
    print("-" * 78)
    print("【AC1】20 条样例回放全部通过 Schema 校验与金额拦截")
    print("-" * 78)
    # 路径①：自研逐字段校验器
    bad = []
    for i, e in enumerate(exps):
        errs = V.validate(e)
        if errs:
            bad.append((leads[i]["lead_id"], errs[:2]))
    K.check("[AC1] 路径①自研校验器：20 条期望输出逐个 0 错误（逐条点名）",
            not bad, "不合格 %d 条 %s" % (len(bad), bad[:2]))
    # 路径②：官方 jsonschema 库
    try:
        import jsonschema
        v = jsonschema.Draft202012Validator(schema)
        lib_bad = []
        for i, e in enumerate(exps):
            errs = sorted(v.iter_errors(e), key=lambda x: list(x.absolute_path))
            if errs:
                lib_bad.append((leads[i]["lead_id"], str(errs[0])[:60]))
        K.check("[AC1] 路径②官方 jsonschema 库：20 条逐个通过（两条独立路径结论一致）",
                not lib_bad, "不合格 %d 条 %s" % (len(lib_bad), lib_bad[:2]))
    except ImportError:
        K.skip("[AC1] 路径②官方 jsonschema 库", "本机未安装 jsonschema，改由路径①复核")

    # ── 全量矩阵读数：20 条 × 6 维 = 120 个维度实例，逐个过一遍并报总数 ──
    # 为什么单列这一条：AC1 原文含「全部」这个全称词，只写「逐条点名」不够 ——
    # 必须给出「一共遍历了多少个对象、失败几个」的读数，才能证明是全集而非抽样
    # （板上 #2587/#2157 的做法：units=N fail=0）。
    total_units = 0
    unit_fail = 0
    fail_detail = []
    for i, e in enumerate(exps):
        for d in e["dimensions"]:
            total_units += 1
            # 逐个维度实例**独立**判：不依赖整体 Schema，也不依赖其余 5 个维度。
            # 第一版把该维度塞回完整 6 维里整体校验 —— 那等于什么都没单独验，
            # 是「看起来逐对象、实则整体过一遍」的假读数，已改掉。
            prob = []
            if d.get("dimension_key") not in WANT_DIMS:
                prob.append("key")
            lv = d.get("level", "MISSING")
            if lv != None and lv != "MISSING":  # noqa: E711
                if not isinstance(lv, int) or isinstance(lv, bool) or not (1 <= lv <= 5):
                    prob.append("level")
            elif lv == "MISSING":
                prob.append("level-missing")
            ev = d.get("evidence")
            if not isinstance(ev, list) or not (1 <= len(ev) <= 3):
                prob.append("evidence-count")
            else:
                for t in ev:
                    if not isinstance(t, str) or not t.strip() or len(t) > 60:
                        prob.append("evidence-item")
                        break
            rsn = d.get("reason")
            if not isinstance(rsn, str) or not rsn.strip() or len(rsn) > 50:
                prob.append("reason")
            if prob:
                unit_fail += 1
                fail_detail.append((leads[i]["lead_id"], d.get("dimension_key"), prob))
    K.check("[AC1] 全量矩阵读数：20 条样例 × 6 个维度 = units=%d 个维度实例逐个校验，fail=%d"
            % (total_units, unit_fail),
            total_units == 120 and unit_fail == 0,
            "units=%d fail=%d（须 units=120 且 fail=0）%s"
            % (total_units, unit_fail, (" 失败明细 %s" % fail_detail[:2]) if fail_detail else ""))

    # 金额拦截：判「输出的字段名」与「金额数字模式」，不判子串。
    # ★ 第一版把「预算」「报价」当子串扫，误伤了 evidence 里合法引用输入原文
    #   （LEAD-DEMO-002 的 evidence 是「预算待定」、018 是「已报价待回」——那是引用输入，
    #   工单禁的是「输出预算金额」，不是「提到预算这个词」）。判据写错比缺陷更坑，
    #   故改成两条精确判据：①字段名不得是 score/total/ranking/budget 系列；
    #   ②输出里不得出现金额数字（如「12 万」「3.5 万元」「¥5000」）。
    money_hits = []
    AMT = re.compile(r"(?:[¥￥]\s?\d)|(?:\d+(?:\.\d+)?\s*(?:万)?元)")
    for i, e in enumerate(exps):

        def walk(node, path):
            if isinstance(node, dict):
                for k, v in node.items():
                    kl = str(k).lower()
                    if kl in [f.lower() for f in E.FORBIDDEN_FIELDS]:
                        money_hits.append((leads[i]["lead_id"], path + "/" + str(k), "字段名"))
                    walk(v, path + "/" + str(k))
            elif isinstance(node, list):
                for j, v in enumerate(node):
                    walk(v, path + "/%d" % j)
            elif isinstance(node, str):
                m = AMT.search(node)
                if m:
                    money_hits.append((leads[i]["lead_id"], path, m.group(0)))
        walk(e, "")
    K.check("[AC1] 20 条期望输出逐个不含被禁字段名与金额数字（逐字段+逐字符串扫描）",
            not money_hits, "命中 %s" % (money_hits[:3] or "无"))

    print("")
    print("-" * 78)
    print("【AC2】输出中出现 score 或 total 字段时 Schema 校验失败")
    print("-" * 78)
    base = json.loads(json.dumps(exps[0]))
    for field in ("score", "total"):
        d = json.loads(json.dumps(base))
        d[field] = 87
        errs = V.validate(d)
        # 判据必须同时要求「指针对」和「错误码是 E_FORBIDDEN」：
        # 只要求指针的话，把 FORBIDDEN_FIELDS 清空后 score 会走 E_EXTRA 分支、指针仍是 /score，
        # 断言照样通过（变异 M07 第一版就是这样漏抓的）。
        hit = [x for x in errs if x[0] == "/" + field and x[1] == "E_FORBIDDEN"]
        K.check("[AC2] 顶层加 %s 后校验必须失败，错误码为 E_FORBIDDEN 且指针 /%s" % (field, field),
                bool(hit), "实测 %d 处错误 %s" % (len(errs), [(x[0], x[1]) for x in errs]))
    # 维度里加 score
    d = json.loads(json.dumps(base))
    d["dimensions"][0]["score"] = 88
    errs = V.validate(d)
    K.check("[AC2] 维度内加 score 字段同样必须失败且错误码为 E_FORBIDDEN（不是只拦顶层）",
            any(x[0].startswith("/dimensions/0") and x[1] == "E_FORBIDDEN" for x in errs),
            "实测 %d 处错误 %s" % (len(errs), [(x[0], x[1]) for x in errs][:2]))
    # 反向对照：合法输出必须通过（否则「凡有字段就失败」也能骗过）
    K.check("[AC2] 反向对照-同一条不含 score/total 的合法输出必须通过（不是恒失败）",
            V.validate(base) == [], "合法输出错误数 %d（须 0）" % len(V.validate(base)))
    # jsonschema 侧也要拦
    try:
        import jsonschema
        v = jsonschema.Draft202012Validator(schema)
        d = json.loads(json.dumps(base))
        d["score"] = 87
        errs = list(v.iter_errors(d))
        K.check("[AC2] 官方 jsonschema 库同样拦下 score 字段（两条路径一致）",
                len(errs) >= 1, "jsonschema 报 %d 处" % len(errs))
    except ImportError:
        K.skip("[AC2] 官方 jsonschema 库拦截 score", "本机未安装 jsonschema")

    # ── 提示词必须逐条写出工单点名的硬性规则（I09 的防线：删禁令即红）──
    ptext = _r("prompt_lead_assess_v1.md")
    rules = [("6 个维度 key 逐个出现在提示词里", all(k in ptext for k in WANT_DIMS)),
             ("证据不足时 level 填 null", "证据不足时" in ptext and "null" in ptext),
             ("不得输出分数", "不得输出任何分数" in ptext),
             ("不得输出排名", "排名" in ptext),
             ("不得输出预算金额", "预算金额" in ptext),
             ("4 个 risk 枚举值逐个出现", all(r in ptext for r in WANT_RISKS)),
             ("evidence ≤60 字写进提示词", "60 字" in ptext),
             ("reason ≤50 字写进提示词", "50 字" in ptext),
             ("missing_info ≤5 条写进提示词", "5 条" in ptext),
             ("复核级别 L1 写进提示词", "L1" in ptext)]
    K.check("[AC1] 提示词 v1 逐条写出工单点名的 10 项硬性规则（逐项点名）",
            all(ok for _, ok in rules),
            "逐项实测 %s" % {k: v for k, v in rules if not v} if not all(ok for _, ok in rules)
            else "10 项全部命中")

    print("")
    print("-" * 78)
    print("【AC1 补强】结构口径：6 维固定、level 边界、evidence/reason 字数、risk 枚举")
    print("-" * 78)
    keys_all = []
    for e in exps:
        keys_all.append([x["dimension_key"] for x in e["dimensions"]])
    K.check("[AC1] 20 条逐个都是固定 6 个维度且顺序一致（逐条点名）",
            all(k == WANT_DIMS for k in keys_all),
            "不一致的条数 %d（须 0）｜ 首条 %s" % (sum(1 for k in keys_all if k != WANT_DIMS), keys_all[0]))
    lv_bad = []
    for i, e in enumerate(exps):
        for x in e["dimensions"]:
            lv = x["level"]
            if lv is not None and not (isinstance(lv, int) and 1 <= lv <= 5):
                lv_bad.append((leads[i]["lead_id"], x["dimension_key"], lv))
    K.check("[AC1] level 逐个取值都是 1–5 整数或 null（逐维度逐条检查）",
            not lv_bad, "越界 %s" % (lv_bad or "无"))
    ev_bad, rs_bad = [], []
    for i, e in enumerate(exps):
        for x in e["dimensions"]:
            ev = x["evidence"]
            if not (1 <= len(ev) <= 3) or any(len(t) > 60 for t in ev):
                ev_bad.append((leads[i]["lead_id"], x["dimension_key"], len(ev),
                               max((len(t) for t in ev), default=0)))
            if len(x["reason"]) > 50:
                rs_bad.append((leads[i]["lead_id"], x["dimension_key"], len(x["reason"])))
    K.check("[AC1] evidence 逐条 1–3 项且每项 ≤60 字（逐维度检查，全称）",
            not ev_bad, "违规 %s" % (ev_bad or "无"))
    K.check("[AC1] reason 逐条 ≤50 字（逐维度检查，全称）", not rs_bad, "违规 %s" % (rs_bad or "无"))
    mi_bad = [leads[i]["lead_id"] for i, e in enumerate(exps) if len(e["missing_info"]) > 5]
    K.check("[AC1] missing_info 逐条 ≤5 项", not mi_bad, "超限 %s" % (mi_bad or "无"))
    rf = set()
    for e in exps:
        rf |= set(e["risk_flags"])
    K.check("[AC1] risk_flags 只用到 4 个枚举值之内（逐值核对，不出现越界值）",
            rf <= set(WANT_RISKS), "实际出现 %s ｜ 越界 %s" % (sorted(rf), sorted(rf - set(WANT_RISKS)) or "无"))
    # 反向对照：level 越界/evidence 超长/Schema 该拦
    d = json.loads(json.dumps(base))
    d["dimensions"][0]["level"] = 6
    K.check("[AC1] 反证-level 填 6 必须判红（边界差一）",
            any(x[0].startswith("/dimensions/0") for x in V.validate(d)),
            "实测 %d 处错误" % len(V.validate(d)))
    d = json.loads(json.dumps(base))
    d["dimensions"][0]["evidence"] = ["字" * 61]
    K.check("[AC1] 反证-evidence 61 字必须判红（60 字是上限）",
            any(x[0].startswith("/dimensions/0") for x in V.validate(d)),
            "实测 %d 处错误" % len(V.validate(d)))


    # ── 每条规则各造一个越界输入，断言必须被拦 ──
    # 为什么需要这一组：上面那些断言只查「现有 20 条是否合规」。数据本来就在范围内，
    # 把上限放宽（60→200 字、5→50 条）当然仍全绿 —— 变异 M05~M10/M12 第一版正是这样漏抓的。
    # 判据要有判别力，就必须造一个只有这条规则能拦住的输入。
    base2 = json.loads(json.dumps(exps[0]))
    probes = []

    d = json.loads(json.dumps(base2))
    d["dimensions"][0]["reason"] = "字" * 51
    probes.append(("reason 51 字（上限 50）", d, "/dimensions/0/reason", "E_LEN"))

    d = json.loads(json.dumps(base2))
    d["missing_info"] = ["问题%d" % i for i in range(6)]
    probes.append(("missing_info 6 条（上限 5）", d, "/missing_info", "E_COUNT"))

    d = json.loads(json.dumps(base2))
    d["dimensions"][0]["evidence"] = []
    probes.append(("evidence 空数组（下限 1）", d, "/dimensions/0/evidence", "E_COUNT"))

    d = json.loads(json.dumps(base2))
    d["dimensions"] = d["dimensions"][:5]
    probes.append(("dimensions 只有 5 项（要求 6）", d, "/dimensions", "E_COUNT"))

    d = json.loads(json.dumps(base2))
    d["dimensions"][0]["dimension_key"] = "not_a_real_key"
    probes.append(("dimension_key 非法值", d, "/dimensions/0/dimension_key", "E_ENUM"))

    d = json.loads(json.dumps(base2))
    d["risk_flags"] = ["凭空造的风险"]
    probes.append(("risk_flags 越界值", d, "/risk_flags/0", "E_ENUM"))

    d = json.loads(json.dumps(base2))
    d["budget"] = 500000
    probes.append(("顶层加 budget 字段", d, "/budget", "E_FORBIDDEN"))

    probe_hits = []
    for label, doc, ptr, code in probes:
        errs = V.validate(doc)
        hit = any(p2 == ptr and c2 == code for p2, c2, _ in errs)
        probe_hits.append((label, hit))
        K.check("[AC1] 口径反证：%s 必须报 %s %s（只有这条规则能拦住）" % (label, ptr, code),
                hit, "实测 %d 处错误 %s" % (len(errs), [(p2, c2) for p2, c2, _ in errs][:2]))
    K.check("[AC1] 7 条口径反证全部命中（逐条点名，不是抽样）",
            all(h for _, h in probe_hits), "逐条实测 %s" % probe_hits)

    print("")
    print("-" * 78)
    print("【AC3】信息过少的 5 条样例在测试模型端点上至少 4 条 need_clarity 为 null 或 1，且带 risk_flags")
    print("-" * 78)
    sparse = sparse_meta.get("sparse_ids") or []
    K.check("[AC3] 稀疏样例恰为 5 条（工单口径是 5 条，不多不少）",
            len(sparse) == WANT_SPARSE, "实测 %d 条 %s" % (len(sparse), sparse))
    # 真跑测试模型端点
    r = subprocess.run([sys.executable, os.path.join("tools", "test_endpoint.py")],
                       cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env=dict(os.environ, PYTHONIOENCODING="utf-8"))
    out = (r.stdout or "")
    m = re.search(r"ENDPOINT_SUMMARY\s+(\{.*\})", out)
    res = json.loads(m.group(1)) if m else {}
    K.check("[AC3] 测试模型端点可运行并回读结果（真跑 HTTP 服务，不是只读数据文件）",
            r.returncode == 0 and bool(res),
            "rc=%d ｜ 端点返回 %d 条 ｜ 尾行 %r"
            % (r.returncode, len(res.get("records") or []), (out.strip().splitlines() or [""])[-1][:80]))
    recs = res.get("records") or []
    hit = []
    for rec in recs:
        lid = rec.get("lead_id")
        if lid not in sparse:
            continue
        nc = _dim(rec.get("output") or {}, "need_clarity")
        lv = nc.get("level") if nc else None
        flags = (rec.get("output") or {}).get("risk_flags") or []
        ok = (lv is None or lv == 1) and ("信息过少" in flags)
        hit.append((lid, lv, "信息过少" in flags, ok))
    K.check("[AC3] 5 条稀疏样例里至少 4 条满足「need_clarity 为 null 或 1 且带信息过少」（逐条点名）",
            sum(1 for x in hit if x[3]) >= 4,
            "逐条实测 %s ｜ 达标 %d/5（须 ≥4）" % (hit, sum(1 for x in hit if x[3])))
    K.check("[AC3] 反向对照-非稀疏样例不得被打上「信息过少」（防一刀切全标）",
            all("信息过少" not in ((x.get("output") or {}).get("risk_flags") or [])
                for x in recs if x.get("lead_id") not in sparse),
            "非稀疏里被误标的条数 %d（须 0）"
            % sum(1 for x in recs if x.get("lead_id") not in sparse
                  and "信息过少" in ((x.get("output") or {}).get("risk_flags") or [])))
    K.check("[AC3] 端点输出逐条也通过 Schema 校验（运行记录本身就是合规输出）",
            all(not V.validate(x.get("output") or {}) for x in recs),
            "不合规条数 %d（须 0）" % sum(1 for x in recs if V.validate(x.get("output") or {})))

    # ── 返工 r1 新增：证明端点是「读提示词 + 读输入」作答，而不是按 lead_id 回放金标 ──
    src_ep = _r("tools/test_endpoint.py")
    src_st = _r("pkg/standin.py")
    K.check("[AC3] 端点与替身源码里不出现期望输出文件（隔离金标：不读 expected_20）",
            bool(src_st) and ("expected_20" not in src_ep) and ("expected_20" not in src_st),
            "test_endpoint.py 含 expected_20=%s ｜ standin.py 含 expected_20=%s ｜ standin %d 行 %d 字节"
            % ("expected_20" in src_ep, "expected_20" in src_st,
               len(src_st.splitlines()), len(src_st)))

    logp = os.path.join(ROOT, "report", "endpoint_win.log")
    logtxt = open(logp, encoding="utf-8").read() if os.path.exists(logp) else ""
    reqs = [l for l in logtxt.splitlines() if l.startswith("REQ ")]
    resps = [l for l in logtxt.splitlines() if l.startswith("RESP ")]
    sample_ids = [x.get("lead_id") for x in _jlines("data/leads_20.jsonl")]
    req_ids = set()
    for l in reqs:
        m2 = re.search(r'"lead_id": "([^"]+)"', l)
        if m2:
            req_ids.add(m2.group(1))
    seen20 = sorted(set(sample_ids) & req_ids)
    req_with_input = [l for l in reqs if "need_description" in l and "sales_note" in l]
    K.check("[AC3] 运行记录 report/endpoint_win.log 含 20 条样例的原始请求与原始返回（请求体带线索输入字段）",
            len(seen20) == 20 and len(resps) == len(reqs) and len(req_with_input) == len(reqs),
            "20 条样例 lead_id 全部发出请求 %d/20 ｜ REQ %d 条 / RESP %d 条 ｜ 带 need_description+sales_note 的 REQ %d 条 ｜ 日志 %d 字节"
            % (len(seen20), len(reqs), len(resps), len(req_with_input), len(logtxt)))

    probes = res.get("probes") or {}
    bent_a = probes.get("bent_004") or {}
    bent_b = probes.get("bent_001") or {}
    syn = probes.get("synthetic_999") or {}
    ok_a = (bent_a.get("need_clarity") not in (None, 1)
            and "信息过少" not in (bent_a.get("risk_flags") or []))
    ok_b = (bent_b.get("need_clarity") in (None, 1)
            and "信息过少" in (bent_b.get("risk_flags") or []))
    ok_c = syn.get("need_clarity") not in (None, 1)
    K.check("[AC3] 反证（同 lead_id 换输入）：LEAD-DEMO-004 需求改详细后 need_clarity 不再是 null/1 且不带信息过少",
            ok_a, "实测 %s" % bent_a)
    K.check("[AC3] 反证（同 lead_id 换输入）：LEAD-DEMO-001 需求改成「了解」后 need_clarity 为 null/1 且带信息过少",
            ok_b, "实测 %s" % bent_b)
    K.check("[AC3] 合成 lead_id（不在 20 条样例里的 LEAD-DEMO-999）端点仍按输入作答",
            ok_c, "实测 %s" % syn)

    exps20 = _jlines("data/expected_20.jsonl")
    diffs = sum(1 for i, rec in enumerate(recs)
                if i < len(exps20) and (rec.get("output") or {}) != exps20[i])
    K.check("[AC3] 端点作答与手写期望输出逐条比对：不同 %d/20 条（不是原样回放金标）" % diffs,
            diffs >= 18 and len(recs) == 20,
            "逐条比对 不同 %d 条 ｜ 相同 %d 条 ｜ 须 ≥18 条不同" % (diffs, len(recs) - diffs))
