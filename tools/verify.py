# -*- coding: utf-8 -*-
import os
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "pkg"))
from kitlib import checks


def main():
    try:
        import checks as C
        fn = C.main
    except Exception as e:
        print("[FAIL] 无法载入 pkg/checks.py：%s: %s" % (type(e).__name__, e))
        return 2
    return checks.run(fn)


if __name__ == "__main__":
    sys.exit(main())
