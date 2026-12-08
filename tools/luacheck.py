import sys
from lupa import LuaRuntime
bad = 0
for p in sys.argv[1:]:
    r = LuaRuntime().globals().load(open(p, encoding="utf-8").read())
    ok = not isinstance(r, tuple) or r[0] is not None
    print(p.replace("\\", "/").split("/")[-1], "OK" if ok else r[1])
    bad += not ok
sys.exit(bad)
