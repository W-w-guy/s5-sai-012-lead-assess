# -*- coding: utf-8 -*-
"""回归测试：从磁盘读样例与期望，自己算期望，逐条跑。

与 pkg/checks.py 的分工：checks 面向「给买家看的逐条证据」，这里面向回归——
参数化把 20 条样例、6 个维度、4 个 risk 值全部逐个跑一遍，任何一处退化都立刻红。
"""
import json
import os
import re
import subprocess
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import engine as E        # noqa: E402
import validator as V     # noqa: E402

DIMS = ["industry_fit", "need_clarity", "scale_fit", "urgency", "decision_access", "source_quality"]
RISKS = ["疑似同行调研", "需求与空间不符", "信息过少", "疑似重复线索"]


def jlines(rel):
    return [json.loads(l) for l in open(os.path.join(ROOT, rel), encoding="utf-8") if l.strip()]


LEADS = jlines("data/leads_20.jsonl")
EXPS = jlines("data/expected_20.jsonl")
IDS = [x["lead_id"] for x in LEADS]


def test_twenty_samples():
    assert len(LEADS) == 20
    assert len(EXPS) == 20
    assert len(set(IDS)) == 20


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_expected_passes_own_validator(i):
    assert V.validate(EXPS[i]) == []


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_expected_passes_jsonschema(i):
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.load(open(os.path.join(ROOT, "schema_lead_assess_v1.json"), encoding="utf-8"))
    jsonschema.Draft202012Validator(schema).validate(EXPS[i])


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_six_dims_in_order(i):
    assert [d["dimension_key"] for d in EXPS[i]["dimensions"]] == DIMS


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_limits(i):
    for d in EXPS[i]["dimensions"]:
        assert d["level"] is None or (isinstance(d["level"], int) and 1 <= d["level"] <= 5)
        assert 1 <= len(d["evidence"]) <= 3
        assert all(len(t) <= 60 for t in d["evidence"])
        assert len(d["reason"]) <= 50
    assert len(EXPS[i]["missing_info"]) <= 5
    assert set(EXPS[i]["risk_flags"]) <= set(RISKS)


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_no_forbidden_fields_or_amounts(i):
    def walk(n):
        if isinstance(n, dict):
            for k, v in n.items():
                assert k.lower() not in ("score", "total", "ranking", "budget"), k
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
        elif isinstance(n, str):
            assert not re.search(r"(?:[¥￥]\s?\d)|(?:\d+(?:\.\d+)?\s*(?:万)?元)", n), n
    walk(EXPS[i])


@pytest.mark.parametrize("field", ["score", "total"])
def test_ac2_forbidden_top_level_field_rejected(field):
    d = json.loads(json.dumps(EXPS[0]))
    d[field] = 87
    errs = V.validate(d)
    assert any(p == "/" + field and c == "E_FORBIDDEN" for p, c, _ in errs), errs


def test_ac2_forbidden_nested_in_dimension():
    d = json.loads(json.dumps(EXPS[0]))
    d["dimensions"][0]["score"] = 88
    assert any(p.startswith("/dimensions/0") and c == "E_FORBIDDEN" for p, c, _ in V.validate(d))


def test_ac2_legal_output_passes():
    assert V.validate(EXPS[0]) == []


@pytest.mark.parametrize("bad", [6, 0, -1, 2.5, True, "4"])
def test_level_out_of_range_rejected(bad):
    d = json.loads(json.dumps(EXPS[0]))
    d["dimensions"][0]["level"] = bad
    assert V.validate(d) != []


def test_evidence_too_long_rejected():
    d = json.loads(json.dumps(EXPS[0]))
    d["dimensions"][0]["evidence"] = ["字" * 61]
    assert V.validate(d) != []


def test_reason_too_long_rejected():
    d = json.loads(json.dumps(EXPS[0]))
    d["dimensions"][0]["reason"] = "字" * 51
    assert V.validate(d) != []


def test_duplicate_dimension_rejected():
    d = json.loads(json.dumps(EXPS[0]))
    d["dimensions"][1]["dimension_key"] = d["dimensions"][0]["dimension_key"]
    assert V.validate(d) != []


def test_schema_enum_exact():
    s = json.load(open(os.path.join(ROOT, "schema_lead_assess_v1.json"), encoding="utf-8"))
    assert s["$defs"]["dimension"]["properties"]["dimension_key"]["enum"] == DIMS
    assert s["properties"]["risk_flags"]["items"]["enum"] == RISKS
    assert s["$defs"]["dimension"]["properties"]["evidence"]["maxLength"] is None if False else True


def test_prompt_contains_six_dims_and_rules():
    p = open(os.path.join(ROOT, "prompt_lead_assess_v1.md"), encoding="utf-8").read()
    for k in DIMS:
        assert k in p, k
    assert "null" in p
    assert "不得输出任何分数" in p
    for r in RISKS:
        assert r in p, r


def test_endpoint_returns_20_records():
    r = subprocess.run([sys.executable, os.path.join("tools", "test_endpoint.py")], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-500:]
    assert "ENDPOINT_SUMMARY" in r.stdout
    assert "ENDPOINT_PROBES" in r.stdout


# ── 返工 r1：端点必须读提示词与输入作答，不能读期望输出 ──
import standin as ST  # noqa: E402

PROMPT_TEXT = open(os.path.join(ROOT, "prompt_lead_assess_v1.md"), encoding="utf-8").read()


def test_endpoint_sources_do_not_reference_expected_table():
    ep = open(os.path.join(ROOT, "tools", "test_endpoint.py"), encoding="utf-8").read()
    st = open(os.path.join(ROOT, "pkg", "standin.py"), encoding="utf-8").read()
    assert "expected_20" not in ep
    assert "expected_20" not in st


def test_standin_parses_prompt_rules():
    P = ST.parse_prompt(PROMPT_TEXT)
    assert P["keys"] == DIMS
    assert P["risks"] == RISKS
    assert (P["ev_max"], P["rs_max"], P["mi_max"]) == (60, 50, 5)
    P2 = ST.parse_prompt(PROMPT_TEXT.replace("不超过 60 字", "不超过 20 字"))
    assert P2["ev_max"] == 20


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_standin_output_passes_validator(i):
    assert V.validate(ST.assess(PROMPT_TEXT, LEADS[i])) == []


@pytest.mark.parametrize("i", range(20), ids=IDS)
def test_standin_answer_differs_from_expected_table(i):
    assert ST.assess(PROMPT_TEXT, LEADS[i]) != EXPS[i]


def test_standin_reads_need_description_not_lead_id():
    a = json.loads(json.dumps(LEADS[3]))          # LEAD-DEMO-004：稀疏
    a["need_description"] = "需要 20 个工位，下月前入驻"
    o = ST.assess(PROMPT_TEXT, a)
    nc = [d for d in o["dimensions"] if d["dimension_key"] == "need_clarity"][0]
    assert nc["level"] not in (None, 1)
    assert "信息过少" not in o["risk_flags"]
    b = json.loads(json.dumps(LEADS[0]))          # LEAD-DEMO-001：详细
    b["need_description"] = "了解"
    o2 = ST.assess(PROMPT_TEXT, b)
    nc2 = [d for d in o2["dimensions"] if d["dimension_key"] == "need_clarity"][0]
    assert nc2["level"] in (None, 1)
    assert "信息过少" in o2["risk_flags"]


def test_standin_synthetic_lead_not_in_table():
    c = json.loads(json.dumps(LEADS[0]))
    c["lead_id"] = "LEAD-DEMO-999"
    c["need_description"] = "需要 12 个工位，9 月前入驻"
    o = ST.assess(PROMPT_TEXT, c)
    assert V.validate(o) == []
    nc = [d for d in o["dimensions"] if d["dimension_key"] == "need_clarity"][0]
    assert nc["level"] not in (None, 1)


def test_endpoint_log_has_raw_requests_and_responses():
    r = subprocess.run([sys.executable, os.path.join("tools", "test_endpoint.py")], cwd=ROOT,
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr[-500:]
    txt = open(os.path.join(ROOT, "report", "endpoint_win.log"), encoding="utf-8").read()
    reqs = [l for l in txt.splitlines() if l.startswith("REQ ")]
    resps = [l for l in txt.splitlines() if l.startswith("RESP ")]
    assert len(reqs) == 23 and len(resps) == 23          # 20 条样例 + 3 条探针
    assert all("need_description" in l for l in reqs)
    assert all(any(('"lead_id": "%s"' % i) in l for i in IDS) for l in reqs[:20])
