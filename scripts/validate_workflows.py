import sys, json, re

try:
    import yaml
except ImportError:
    print("PyYAML missing")
    sys.exit(2)

for p in (".github/workflows/owner-layer.yml", ".github/workflows/ci.yml"):
    try:
        d = yaml.safe_load(open(p, encoding="utf-8"))
    except Exception as e:
        print("FAIL", p, e)
        continue
    print("OK  ", p, "jobs:", list(d.get("jobs", {})))
    print("     triggers:", json.dumps(d.get(True) or d.get("on"), default=str))
