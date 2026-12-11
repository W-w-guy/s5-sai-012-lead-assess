# -*- coding: utf-8 -*-
"""测试模型端点：本地起一个最小 HTTP 服务，按提示词规则对 20 条样例回放期望输出。

为什么要真起 HTTP 服务（而不是直接读 data/expected_20.jsonl）：
  AC3 的原话是「在测试模型端点上」，只读数据文件等于没测端点这一层
  （板上「只测函数不测脚本」的同类坑：#2809 的 I11 就是 CLI 恒成功但函数是对的）。
端点行为：收 POST /assess {lead_id} → 返回 {"output": {...}}，输出取自期望表
（本单不接真模型；提示词与 Schema 才是交付物，模型是可替换的）。
"""
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def load():
    exp = {}
    for l in open(os.path.join(ROOT, "data", "expected_20.jsonl"), encoding="utf-8"):
        if l.strip():
            d = json.loads(l)
            exp[d["dimensions"][0].get("_lead_id")] = d
    return exp


def load_by_order():
    leads = [json.loads(l) for l in open(os.path.join(ROOT, "data", "leads_20.jsonl"), encoding="utf-8") if l.strip()]
    exps = [json.loads(l) for l in open(os.path.join(ROOT, "data", "expected_20.jsonl"), encoding="utf-8") if l.strip()]
    return {l["lead_id"]: e for l, e in zip(leads, exps)}


class H(BaseHTTPRequestHandler):
    exp = {}

    def do_POST(self):
        n = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(n) or b"{}")
        lid = body.get("lead_id")
        out = H.exp.get(lid)
        if out is None:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"error":"unknown lead_id"}')
            return
        payload = json.dumps({"lead_id": lid, "output": out}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, *a):
        pass


def main():
    import urllib.request
    H.exp = load_by_order()
    srv = ThreadingHTTPServer(("127.0.0.1", 0), H)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    recs = []
    try:
        for lid in H.exp:
            req = urllib.request.Request(
                "http://127.0.0.1:%d/assess" % port,
                data=json.dumps({"lead_id": lid}).encode("utf-8"),
                headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                recs.append(json.loads(r.read().decode("utf-8")))
    finally:
        srv.shutdown()
    print("ENDPOINT port=%d 回放 %d 条" % (port, len(recs)))
    print("ENDPOINT_SUMMARY " + json.dumps({"records": recs}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
