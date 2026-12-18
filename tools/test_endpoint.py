# -*- coding: utf-8 -*-
"""测试模型端点：本地起一个最小 HTTP 服务，收到线索输入后按提示词规则作答。

AC3 的原话是「在测试模型端点上」。上一版端点按 lead_id 从手写期望输出表里取
期望输出原样返回 —— 那等于把金标回放一遍，证明不了提示词在端点上的表现（退回意见已点名）。
这一版端点做两件事：
  1) 启动时读 `prompt_lead_assess_v1.md` 正文，解析出 6 个维度 key、字数上限与风险枚举；
  2) 收到 POST /assess（body 是一条线索的完整输入，字段与 data/leads_20.jsonl 一致）后，
     交给 pkg/standin.py 的规则替身：只读这条输入里的字段逐维度判 level 并引用原文作
     evidence。端点与替身都不打开任何金标文件（见 verify 的源码隔离断言）。

每次调用的原始请求与原始返回逐行写入 report/endpoint_win.log（AC3 要的「附运行记录」）。
除 20 条样例回放外，另发三条探针（同 lead_id 换输入 → 输出必须跟着变；合成 lead_id →
仍能作答），直接证明作答来自输入而不是按 lead_id 查表。
"""
import hashlib
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
import standin as ST  # noqa: E402

PROMPT_REL = "prompt_lead_assess_v1.md"
REPORT_REL = os.path.join("report", "endpoint_win.log")


def load_leads():
    """只用输入文件 data/leads_20.jsonl（不读期望输出）。"""
    with open(os.path.join(ROOT, "data", "leads_20.jsonl"), encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def load_prompt():
    with open(os.path.join(ROOT, PROMPT_REL), encoding="utf-8") as f:
        return f.read()


LOG = []


class H(BaseHTTPRequestHandler):
    prompt = ""

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(n) or b"{}"
        req = json.loads(raw.decode("utf-8"))
        out = ST.assess(H.prompt, req)
        payload = json.dumps({"lead_id": req.get("lead_id"), "output": out},
                             ensure_ascii=False).encode("utf-8")
        LOG.append("REQ " + json.dumps(req, ensure_ascii=False, sort_keys=True))
        LOG.append("RESP " + payload.decode("utf-8"))
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


def post(port, lead):
    import urllib.request
    req = urllib.request.Request(
        "http://127.0.0.1:%d/assess" % port,
        data=json.dumps(lead, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode("utf-8"))


def _brief(out):
    nc = [d for d in (out or {}).get("dimensions", []) if d.get("dimension_key") == "need_clarity"]
    return {"need_clarity": nc[0].get("level") if nc else None,
            "risk_flags": (out or {}).get("risk_flags") or []}


def main():
    prompt = load_prompt()
    leads = load_leads()
    H.prompt = prompt
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    recs = []
    probes = {}
    try:
        for lead in leads:
            recs.append(post(port, lead))
        by_id = {l["lead_id"]: l for l in leads}
        # 探针 A：同 lead_id 把需求描述改成详细内容 → need_clarity 必须不再是 null/1 且不带「信息过少」
        a = json.loads(json.dumps(by_id["LEAD-DEMO-004"], ensure_ascii=False))
        a["need_description"] = "需要 20 个工位，下月前入驻"
        probes["bent_004"] = _brief(post(port, a)["output"])
        # 探针 B：同 lead_id 把需求描述改成笼统一句话 → need_clarity 必为 null/1 且带「信息过少」
        b = json.loads(json.dumps(by_id["LEAD-DEMO-001"], ensure_ascii=False))
        b["need_description"] = "了解"
        probes["bent_001"] = _brief(post(port, b)["output"])
        # 探针 C：合成一个不在 20 条里的 lead_id → 端点仍能作答
        c = json.loads(json.dumps(by_id["LEAD-DEMO-001"], ensure_ascii=False))
        c["lead_id"] = "LEAD-DEMO-999"
        c["need_description"] = "需要 12 个工位，9 月前入驻"
        probes["synthetic_999"] = _brief(post(port, c)["output"])
    finally:
        srv.shutdown()

    os.makedirs(os.path.join(ROOT, "report"), exist_ok=True)
    with open(os.path.join(ROOT, REPORT_REL), "w", encoding="utf-8", newline="\n") as f:
        f.write("# 测试模型端点运行记录（原始请求 / 原始返回）\n")
        f.write("# 提示词 %s sha256=%s\n" % (PROMPT_REL, hashlib.sha256(prompt.encode("utf-8")).hexdigest()))
        f.write("# 作答方式：pkg/standin.py 按提示词参数与请求里的线索字段逐维度作答（不读期望输出）\n")
        for line in LOG:
            f.write(line + "\n")
        f.write("PROBES " + json.dumps(probes, ensure_ascii=False) + "\n")
        f.write("ENDPOINT_SUMMARY " + json.dumps(
            {"records": recs, "probes": probes}, ensure_ascii=False) + "\n")

    print("ENDPOINT port=%d 作答 %d 条（读提示词 %d 字 + 每条线索输入）" % (port, len(recs), len(prompt)))
    print("ENDPOINT_PROBES " + json.dumps(probes, ensure_ascii=False))
    print("ENDPOINT_SUMMARY " + json.dumps(
        {"records": recs, "probes": probes}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
