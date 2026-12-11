# -*- coding: utf-8 -*-
"""逐字段校验器（与 JSON Schema 互不依赖的第二条路径）。"""
import engine as E


def validate(doc):
    """返回 [(JSON 指针, 错误码, 说明)]，空列表即通过。"""
    errs = []

    def err(p, code, msg):
        errs.append((p, code, msg))

    if not isinstance(doc, dict):
        return [("/", "E_TYPE", "顶层必须是 JSON 对象")]

    allowed = {"dimensions", "missing_info", "risk_flags"}
    extra = sorted(set(doc) - allowed)
    for f in extra:
        if f in E.FORBIDDEN_FIELDS:
            err("/" + f, "E_FORBIDDEN", "不得输出 %s（工单：AI 不得输出分数/排名/预算金额）" % f)
        else:
            err("/" + f, "E_EXTRA", "不允许的字段 %s" % f)
    for r in ("dimensions", "missing_info", "risk_flags"):
        if r not in doc:
            err("/" + r, "E_REQUIRED", "缺少必填字段 %s" % r)

    dims = doc.get("dimensions")
    if isinstance(dims, list):
        if len(dims) != 6:
            err("/dimensions", "E_COUNT", "dimensions 必须恰 6 项，当前 %d 项" % len(dims))
        seen = []
        for i, d in enumerate(dims):
            base = "/dimensions/%d" % i
            if not isinstance(d, dict):
                err(base, "E_TYPE", "dimensions[%d] 必须是对象" % i)
                continue
            for f in sorted(set(d) - {"dimension_key", "level", "evidence", "reason"}):
                if f in E.FORBIDDEN_FIELDS:
                    err(base + "/" + f, "E_FORBIDDEN", "维度内不得输出 %s" % f)
                else:
                    err(base + "/" + f, "E_EXTRA", "维度内不允许的字段 %s" % f)
            k = d.get("dimension_key")
            if k not in E.DIM_KEYS:
                err(base + "/dimension_key", "E_ENUM", "dimension_key=%r 不在 6 个固定值内" % (k,))
            else:
                seen.append(k)
            lv = d.get("level", "MISSING")
            if lv == "MISSING":
                err(base + "/level", "E_REQUIRED", "缺少 level（证据不足时应显式填 null）")
            elif lv is not None:
                if not isinstance(lv, int) or isinstance(lv, bool):
                    err(base + "/level", "E_TYPE", "level 必须是整数或 null，当前 %r" % (lv,))
                elif not (E.LEVEL_MIN <= lv <= E.LEVEL_MAX):
                    err(base + "/level", "E_RANGE",
                        "level 必须是 %d–%d，当前 %r" % (E.LEVEL_MIN, E.LEVEL_MAX, lv))
            ev = d.get("evidence")
            if not isinstance(ev, list):
                err(base + "/evidence", "E_TYPE", "evidence 必须是数组")
            else:
                if not (E.EVIDENCE_MIN_ITEMS <= len(ev) <= E.EVIDENCE_MAX_ITEMS):
                    err(base + "/evidence", "E_COUNT",
                        "evidence 必须 %d–%d 条，当前 %d 条"
                        % (E.EVIDENCE_MIN_ITEMS, E.EVIDENCE_MAX_ITEMS, len(ev)))
                for j, t in enumerate(ev):
                    if not isinstance(t, str) or not t.strip():
                        err("%s/evidence/%d" % (base, j), "E_TYPE", "evidence 项必须是非空字符串")
                    elif len(t) > E.EVIDENCE_MAX_CHARS:
                        err("%s/evidence/%d" % (base, j), "E_LEN",
                            "evidence 每条 ≤%d 字，当前 %d 字" % (E.EVIDENCE_MAX_CHARS, len(t)))
            rs = d.get("reason")
            if not isinstance(rs, str) or not rs.strip():
                err(base + "/reason", "E_REQUIRED", "reason 必须是非空字符串")
            elif len(rs) > E.REASON_MAX_CHARS:
                err(base + "/reason", "E_LEN",
                    "reason ≤%d 字，当前 %d 字" % (E.REASON_MAX_CHARS, len(rs)))
        if len(dims) == 6:
            if sorted(seen) != sorted(E.DIM_KEYS):
                miss = sorted(set(E.DIM_KEYS) - set(seen))
                dup = sorted({k for k in seen if seen.count(k) > 1})
                err("/dimensions", "E_ENUM",
                    "6 个 dimension_key 必须各出现一次 ｜ 缺 %s ｜ 重复 %s" % (miss or "无", dup or "无"))

    mi = doc.get("missing_info")
    if isinstance(mi, list):
        if len(mi) > E.MISSING_INFO_MAX:
            err("/missing_info", "E_COUNT",
                "missing_info ≤%d 条，当前 %d 条" % (E.MISSING_INFO_MAX, len(mi)))
        for j, t in enumerate(mi):
            if not isinstance(t, str) or not t.strip():
                err("/missing_info/%d" % j, "E_TYPE", "missing_info 项必须是非空字符串")
    elif mi is not None and "missing_info" in doc:
        err("/missing_info", "E_TYPE", "missing_info 必须是数组")

    rf = doc.get("risk_flags")
    if isinstance(rf, list):
        for j, t in enumerate(rf):
            if t not in E.RISK_FLAGS:
                err("/risk_flags/%d" % j, "E_ENUM",
                    "risk_flags 只能取 %s，当前 %r" % (" / ".join(E.RISK_FLAGS), t))
    elif rf is not None and "risk_flags" in doc:
        err("/risk_flags", "E_TYPE", "risk_flags 必须是数组")

    return errs
