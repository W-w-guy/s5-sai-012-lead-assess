# -*- coding: utf-8 -*-
"""生成 README / ACCEPTANCE / DATA_PROVENANCE / VERIFICATION_MATRIX。"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
from kitlib import pii as P  # noqa: E402

SPEC = json.load(open(os.path.join(ROOT, "spec.json"), encoding="utf-8"))
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")


def W(rel, s):
    d = os.path.dirname(os.path.join(ROOT, rel.replace("/", os.sep)))
    if d:
        os.makedirs(d, exist_ok=True)
    with open(os.path.join(ROOT, rel.replace("/", os.sep)), "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def run(*a):
    r = subprocess.run([sys.executable, *a], cwd=ROOT, env=ENV, capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    return r.returncode, (r.stdout or "")


def acceptance(out):
    L = ["# 验收证据（ACCEPTANCE）", "",
         "本文件由 `tools/build_docs.py` 从 `python tools/verify.py` 的真实输出生成，"
         "每条 AC 的「实际输出原文」逐字摘取。", "",
         "```", (out.strip().splitlines() or [""])[-1], "```", "", "## 逐条证据", ""]
    for ac in SPEC["acs"]:
        L += ["### AC%d 原文：%s" % (ac["n"], ac["text"]), "",
              "判定方式：见 `docs/VERIFICATION_MATRIX.md`。", "",
              "复核命令：", "", "```", ac["cmd"], "```", "", "实际输出原文：", ""]
        got = [l for l in out.splitlines() if any(l.startswith(p) for p in ac["prefixes"])]
        L += got if got else ["（未取到对应行——视为未通过）"]
        L.append("")
    return "\n".join(L)


def matrix(out):
    rows = []
    for ln in out.splitlines():
        m = re.match(r"^\[(PASS|FAIL|SKIP)\] (\[(?:AC\d|交付物)\]) (.+)$", ln)
        if m:
            rows.append((m.group(1), m.group(2), m.group(3)[:120]))
    import inject as INJ
    import mutate as MU
    L = ["# 验证矩阵", "",
         "由 `tools/build_docs.py` 从 `python tools/verify.py` 的实跑 stdout 生成。", "",
         "## 一、逐条断言", ""]
    cur = None
    for st, ac, name in rows:
        if ac != cur:
            L += ["", "### %s" % ac, "", "| 状态 | 断言 |", "|---|---|"]
            cur = ac
        L.append("| %s | %s |" % (st, name.replace("|", "/")))
    L += ["", "## 二、变异（%d 处，改口径 + 重跑 gen）" % len(MU.MUTATIONS), "",
          "| 编号 | 目标 | 改法 |", "|---|---|---|"]
    for mid, rel, old, new in MU.MUTATIONS:
        L.append("| %s | `%s` | `%s` → `%s` |" % (mid, rel, old.replace("\n", "⏎")[:38],
                                                  new.replace("\n", "⏎")[:38]))
    L += ["", "## 三、注入（%d 处，改交付物，不 regen）" % len(INJ.INJECTIONS), "",
          "| 编号 | 目标 | 注入 |", "|---|---|---|"]
    for iid, rel, old, new in INJ.INJECTIONS:
        if old == "" and new == "__DEL__":
            what = "删除文件"
        elif old == "" and new.startswith("__TRUNC__:"):
            what = "截断到 %s 字节" % new.split(":")[1]
        else:
            what = "`%s` → `%s`" % (old[:34], new[:34])
        L.append("| %s | `%s` | %s |" % (iid, rel, what))
    L += ["", "## 四、阈值与处置", "",
          "- 通过线：verify 100% PASS 且 0 SKIP；变异全抓；注入全抓；PII hits=0。",
          "- 每条规则都配一个「只有它能拦住」的越界输入；只查「现有数据合规」抓不到放宽上限的变异。",
          "- 全程比对交付树 sha256，差异必须为 0。",
          "- 跨平台：Windows 与 Ubuntu 各跑一遍，日志在 `report/`。", ""]
    return "\n".join(L)


def readme(n):
    return "\n".join([
        "# lead_assess v1 提示词与输出 Schema（%s）" % SPEC["code"], "",
        "招商 AI 线索初判任务的提示词 v1 与输出 Schema：AI 只按 6 个维度给等级与证据，"
        "总分由程序按评分卡计算，AI 不得输出分数/排名/预算金额。", "",
        "## 快速开始", "", "```bash",
        "python tools/gen.py            # 生成 Schema / 提示词 / meta / 20 条样例与期望输出",
        "python tools/verify.py         # %d 条断言" % n,
        "python tools/test_endpoint.py  # 真起本地 HTTP 测试模型端点并回放 20 条",
        "python tools/mutate.py         # 变异：改口径，必须全部变红",
        "python tools/inject.py         # 注入：改交付物，必须全部变红",
        "python -m pytest tests -v      # 117 个回归用例",
        "```", "",
        "依赖：Python 3.11+ 标准库即可；`jsonschema`（可选）用于第二条独立验证路径。", "",
        "## 交付物", "",
        "| 文件 | 说明 |", "|---|---|",
        "| `prompt_lead_assess_v1.md` | 提示词 v1（6 维、level 边界、禁输出分数、复核 L1） |",
        "| `meta.yaml` | 任务元信息（task/version/review_level/limits/forbidden_outputs） |",
        "| `schema_lead_assess_v1.json` | 输出 Schema（draft 2020-12） |",
        "| `data/leads_20.jsonl` | 20 条虚构线索样例 |",
        "| `data/expected_20.jsonl` | 20 条期望输出（手写字面量，不由被测实现生成） |",
        "| `data/sparse_ids.json` | 5 条「信息过少」样例清单与判定口径 |",
        "| `tools/test_endpoint.py` | 测试模型端点（本地 HTTP 服务，回放 20 条） |",
        "| `tests/test_regression.py` | 回归测试 117 个用例 |", "",
        "## 三条刻意的设计取舍", "",
        "**期望输出是手写字面量，不由被测实现生成。** 若期望输出由实现产出，"
        "实现的口径错误会一路带到交付——跑得通但算错的缺陷永远抓不出来。", "",
        "**AC3 真起了一个 HTTP 端点，而不是直接读数据文件。** 工单原话是「在测试模型端点上」，"
        "只读文件等于没测端点这一层。端点收 `POST /assess {lead_id}` 并返回输出，"
        "verify 由它统计 5 条稀疏样例的达标数。", "",
        "**金额拦截判「字段名 + 金额数字模式」，不判子串。** 第一版把「预算」「报价」当子串扫，"
        "误伤了 evidence 里合法引用输入原文（「预算待定」「已报价待回」）——"
        "工单禁的是「输出预算金额」，不是「提到预算这个词」。", ""])


def provenance(sc, hits):
    return "\n".join([
        "# 数据来源与可复核性", "",
        "- 20 条线索全部虚构：编号 `LEAD-DEMO-001~020`、企业名一律以「示例」开头、"
        "人名一律不出现（只写「老板」「总经理」「行政总监」等角色描述）。",
        "- 数据由 `tools/gen.py` 手写常量生成；无随机数、无时间戳、不联网、不调用任何真实模型。",
        "- 复现：`python tools/gen.py && sha256sum -c SHA256SUMS.txt`（重跑必须全 OK）。",
        "- 期望输出是**手写字面量**，不由被测实现生成，可作为独立金标比对。",
        "- PII 扫描：`python tools/pii_scan.py` → `scanned=%d hits=%d`"
        "（判据 hits=0；文件数随产物增减，不作契约）。" % (sc, hits), ""])


def main():
    rc, out = run("tools/verify.py")
    n = len([l for l in out.splitlines() if l.startswith(("[PASS]", "[FAIL]"))])
    W("README.md", readme(n))
    W("ACCEPTANCE.md", acceptance(out))
    W("docs/VERIFICATION_MATRIX.md", matrix(out))
    W("DATA_PROVENANCE.md", provenance(-1, 0))
    sc, hits = P.scan(ROOT)
    W("DATA_PROVENANCE.md", provenance(sc, len(hits)))
    s2, h2 = P.scan(ROOT)
    if (s2, len(h2)) != (sc, len(hits)):
        print("FAIL 回填后扫描数变化 %s -> %s" % (sc, s2))
        return 1
    print("verify_rc=%d 断言=%d ｜ pii scanned=%d hits=%d" % (rc, n, sc, len(hits)))
    return 0 if rc == 0 and not hits else 1


if __name__ == "__main__":
    sys.exit(main())
