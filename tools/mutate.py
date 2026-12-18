# -*- coding: utf-8 -*-
"""变异：改口径代码，先重跑 gen 让产物跟上，再断言 verify 必须变红。"""
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile

NL = chr(10)


def J(*lines):
    return NL.join(lines)


MUTATIONS = [
    ("M01", "pkg/engine.py",
     J('DIM_KEYS = [d[0] for d in DIMENSIONS]'),
     J('DIM_KEYS = [d[0] for d in DIMENSIONS if d[0] != "source_quality"]')),
    ("M02", "pkg/engine.py",
     J('RISK_FLAGS = ["疑似同行调研", "需求与空间不符", "信息过少", "疑似重复线索"]'),
     J('RISK_FLAGS = ["疑似同行调研", "信息过少", "疑似重复线索"]')),
    ("M03", "pkg/engine.py",
     J('LEVEL_MIN, LEVEL_MAX = 1, 5'),
     J('LEVEL_MIN, LEVEL_MAX = 1, 9')),
    ("M04", "pkg/engine.py",
     J('EVIDENCE_MAX_CHARS = 60'),
     J('EVIDENCE_MAX_CHARS = 200')),
    ("M05", "pkg/engine.py",
     J('REASON_MAX_CHARS = 50'),
     J('REASON_MAX_CHARS = 500')),
    ("M06", "pkg/engine.py",
     J('MISSING_INFO_MAX = 5'),
     J('MISSING_INFO_MAX = 50')),
    ("M07", "pkg/engine.py",
     J('FORBIDDEN_FIELDS = ["score", "total", "ranking", "rank", "budget", "budget_amount"]'),
     J('FORBIDDEN_FIELDS = []')),
    ("M08", "pkg/engine.py",
     J('EVIDENCE_MIN_ITEMS, EVIDENCE_MAX_ITEMS = 1, 3'),
     J('EVIDENCE_MIN_ITEMS, EVIDENCE_MAX_ITEMS = 0, 3')),
    ("M09", "pkg/validator.py",
     J('        if len(dims) != 6:'),
     J('        if False:')),
    ("M10", "pkg/validator.py",
     J('            if k not in E.DIM_KEYS:'),
     J('            if False:')),
    ("M11", "tools/gen.py",
     J('SPARSE_IDS = ["LEAD-DEMO-004", "LEAD-DEMO-006", "LEAD-DEMO-010",'),
     J('SPARSE_IDS = ["LEAD-DEMO-004",')),
    ("M12", "pkg/validator.py",
     J('        if f in E.FORBIDDEN_FIELDS:'),
     J('        if False:')),
    # 返工 r1 新增：端点是「读输入作答」——把替身的「信息过少」判定改坏，AC3 必须变红
    ("M13", "pkg/standin.py",
     J('    if sparse and "信息过少" in risks_enum:'),
     J('    if False:')),
    # 返工 r1 新增：把端点改回「按 lead_id 回放期望输出」的老毛病，隔离与探针断言必须变红
    ("M14", "tools/test_endpoint.py",
     J('        out = ST.assess(H.prompt, req)'),
     J('        _rows = [json.loads(y) for y in open(os.path.join(ROOT, "data", "expected_20.jsonl"), encoding="utf-8") if y.strip()]',
       '        _i = int(str(req.get("lead_id", "")).split("-")[-1]) - 1',
       '        out = _rows[_i] if 0 <= _i < len(_rows) else ST.assess(H.prompt, req)')),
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
    subprocess.run([sys.executable, os.path.join("tools", "gen.py")], cwd=root, env=env,
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    r = subprocess.run([sys.executable, os.path.join("tools", "verify.py")], cwd=root, env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    lines = (r.stdout or "").strip().splitlines()
    return r.returncode, [l for l in lines if l.startswith("[FAIL]")], (lines[-1] if lines else "")


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    before = _sh(root)
    tmp = tempfile.mkdtemp(prefix="mut_")
    base = os.path.join(tmp, "base")
    shutil.copytree(root, base, ignore=shutil.ignore_patterns(
        "__pycache__", "*.zip", "report", ".pytest_cache", ".git"))
    rc, fails, tail = _run(base)
    print("[%s] 原件必须全绿：%s" % ("OK" if rc == 0 else "FAIL", tail))
    if rc != 0:
        print("  失败示例 %s" % fails[:2])
        return 1
    caught = missed = invalid = 0
    for mid, rel, old, new in MUTATIONS:
        d = tempfile.mkdtemp(prefix="m1_")
        cand = os.path.join(d, "c")
        shutil.copytree(root, cand, ignore=shutil.ignore_patterns(
            "__pycache__", "*.zip", "report", ".pytest_cache", ".git"))
        fp = os.path.join(cand, rel.replace("/", os.sep))
        src = open(fp, encoding="utf-8").read() if os.path.exists(fp) else ""
        if old not in src:
            print("[INVALID] %s 锚点没命中：%s" % (mid, rel))
            invalid += 1
            continue
        open(fp, "w", encoding="utf-8", newline=NL).write(src.replace(old, new, 1))
        if open(fp, encoding="utf-8").read() == src:
            print("[INVALID] %s 写入未改变内容" % mid)
            invalid += 1
            continue
        rc2, fails2, tail2 = _run(cand)
        if rc2 != 0 and fails2:
            print("[CAUGHT] %s -> 测试正确地变红了：%s" % (mid, fails2[0][:110]))
            caught += 1
        elif rc2 != 0:
            print("[WEAK] %s 非零退出但无用例级 FAIL：%s" % (mid, tail2))
            missed += 1
        else:
            print("[MISSED] %s 改坏后仍全绿：%s" % (mid, tail2))
            missed += 1
    after = _sh(root)
    diff = [k for k in set(before) | set(after) if before.get(k) != after.get(k)]
    print("[%s] 交付树只读校验 差异=%d %s" % ("OK" if not diff else "FAIL", len(diff), diff[:5]))
    print("MUTATION SUMMARY  CAUGHT %d / MISSED %d / INVALID %d（共 %d 条）"
          % (caught, missed, invalid, len(MUTATIONS)))
    return 0 if (missed == 0 and invalid == 0 and not diff) else 1


if __name__ == "__main__":
    sys.exit(main())
