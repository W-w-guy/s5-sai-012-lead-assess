# -*- coding: utf-8 -*-
"""注入：往已生成的交付物注入缺陷（绝不 regen，否则注入被覆盖）。"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

IGNORE = shutil.ignore_patterns("__pycache__", "*.zip", "report", ".pytest_cache", ".git")

INJECTIONS = [
    ("I01", "prompt_lead_assess_v1.md", "", "__DEL__"),
    ("I02", "meta.yaml", "", "__DEL__"),
    ("I03", "schema_lead_assess_v1.json", "", "__DEL__"),
    ("I04", "data/leads_20.jsonl", "", "__DEL__"),
    ("I05", "data/expected_20.jsonl", "", "__DEL__"),
    ("I06", "prompt_lead_assess_v1.md", "", "__TRUNC__:300"),
    # 第一版锚点写成 Schema 里的 "score"/"total" —— 但 FORBIDDEN_FIELDS 只在 validator 里，
    # Schema 里根本没有这两个字段（additionalProperties:false 已覆盖），锚点命不中。
    # 改成删 Schema 里 risk_flags 的一个枚举值（真在文件里）。
    ("I07", "schema_lead_assess_v1.json",
     '"enum": [\n          "疑似同行调研",\n          "需求与空间不符",\n          "信息过少",\n          "疑似重复线索"\n        ]',
     '"enum": [\n          "疑似同行调研",\n          "需求与空间不符",\n          "网络异常"\n        ]'),
    ("I08", "data/expected_20.jsonl",
     '"dimension_key": "need_clarity"', '"dimension_key": "need_clar'+chr(34)+'ity"'),
    ("I09", "prompt_lead_assess_v1.md", "不得输出任何分数", "可以输出分数"),
    ("I10", "tests/test_regression.py", "", "__DEL__"),
]


def _sh(root):
    out = {}
    for dp, dns, fns in os.walk(root):
        dns[:] = [d for d in dns if d not in ("__pycache__", "report", ".pytest_cache", ".git")]
        for fn in fns:
            p = os.path.join(dp, fn)
            out[os.path.relpath(p, root).replace(os.sep, "/")] = \
                hashlib.sha256(open(p, "rb").read()).hexdigest()
    return out


def _run(root):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, os.path.join("tools", "verify.py")], cwd=root, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (r.stdout or "").strip().splitlines()
    return r.returncode, [l for l in lines if l.startswith("[FAIL]")], (lines[-1] if lines else "")


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    before = _sh(root)
    tmp = tempfile.mkdtemp(prefix="inj_")
    base = os.path.join(tmp, "base")
    shutil.copytree(root, base, ignore=IGNORE)
    rc, fails, tail = _run(base)
    print("[%s] 原件必须全绿：%s" % ("OK" if rc == 0 else "FAIL", tail))
    if rc != 0:
        print("  失败示例 %s" % fails[:2])
        return 1
    caught = missed = invalid = 0
    for iid, rel, old, new in INJECTIONS:
        d = tempfile.mkdtemp(prefix="i1_")
        cand = os.path.join(d, "c")
        shutil.copytree(root, cand, ignore=IGNORE)
        fp = os.path.join(cand, rel.replace("/", os.sep))
        changed = False
        if old == "" and new == "__DEL__":
            if os.path.exists(fp):
                os.remove(fp)
                changed = True
        elif old == "" and new.startswith("__TRUNC__:"):
            n = int(new.split(":")[1])
            if os.path.exists(fp):
                raw = open(fp, "rb").read()[:n]
                open(fp, "wb").write(raw)
                changed = len(raw) == n
        elif os.path.exists(fp):
            src = open(fp, encoding="utf-8").read()
            if old in src:
                open(fp, "w", encoding="utf-8", newline=chr(10)).write(src.replace(old, new, 1))
                changed = open(fp, encoding="utf-8").read() != src
        if not changed:
            print("[INVALID] %s 注入没生效：%s" % (iid, rel))
            invalid += 1
            continue
        rc2, fails2, tail2 = _run(cand)
        if rc2 != 0 and fails2:
            print("[CAUGHT] %s %s -> 测试正确地变红了：%s" % (iid, rel, fails2[0][:100]))
            caught += 1
        elif rc2 != 0:
            print("[WEAK] %s 非零退出但无用例级 FAIL：%s" % (iid, tail2))
            missed += 1
        else:
            print("[MISSED] %s 注入后仍全绿：%s" % (iid, tail2))
            missed += 1
    after = _sh(root)
    diff = [k for k in set(before) | set(after) if before.get(k) != after.get(k)]
    print("[%s] 交付树只读校验 差异=%d %s" % ("OK" if not diff else "FAIL", len(diff), diff[:5]))
    print("INJECT SUMMARY  抓到 %d/%d，未抓 %d，失效 %d" % (caught, len(INJECTIONS), missed, invalid))
    return 0 if (missed == 0 and invalid == 0 and not diff) else 1


if __name__ == "__main__":
    sys.exit(main())
