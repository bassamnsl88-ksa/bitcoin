"""push_via_api.py — يدفع ملفات محددة إلى GitHub عبر REST API (بلا git binary).

    python3 scripts/push_via_api.py <token> <owner/repo> <branch> <message> <files...>

ينشئ blobs + tree + commit على أساس رأس الفرع الحالي، ثم يحدّث المرجع.
"""
import base64
import json
import sys
import time
import urllib.request

TOKEN = sys.argv[1]
REPO = sys.argv[2]
BRANCH = sys.argv[3]
MESSAGE = sys.argv[4]
FILES = sys.argv[5:]

API = "https://api.github.com"
AUTHOR = {"name": "MR.BASSAM ALI ALNAHDI", "email": "bassamnsl88@gmail.com"}


def call(method, path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    if method == "GET":
        path += ("&" if "?" in path else "?") + "cb=%d" % time.time_ns()
    req = urllib.request.Request(API + path, data=data, method=method)
    req.add_header("Authorization", "Bearer " + TOKEN)
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("User-Agent", "owner-push")
    req.add_header("Cache-Control", "no-cache")
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=60) as r:
        body = r.read()
    return json.loads(body) if body else {}


head = call("GET", f"/repos/{REPO}/git/ref/heads/{BRANCH}")
parent = head["object"]["sha"]
parent_commit = call("GET", f"/repos/{REPO}/git/commits/{parent}")
base_tree = parent_commit["tree"]["sha"]
print("parent", parent[:10], "tree", base_tree[:10])

entries = []
for path in FILES:
    raw = open(path, "rb").read()
    blob = call("POST", f"/repos/{REPO}/git/blobs",
                {"content": base64.b64encode(raw).decode(), "encoding": "base64"})
    entries.append({"path": path, "mode": "100755" if path.endswith(".py") else "100644",
                    "type": "blob", "sha": blob["sha"]})
    print(f"  blob {path} ({len(raw)} B)")

tree = call("POST", f"/repos/{REPO}/git/trees", {"base_tree": base_tree, "tree": entries})
commit = call("POST", f"/repos/{REPO}/git/commits",
              {"message": MESSAGE, "tree": tree["sha"], "parents": [parent],
               "author": AUTHOR, "committer": AUTHOR})
print("commit", commit["sha"][:10])
call("PATCH", f"/repos/{REPO}/git/refs/heads/{BRANCH}",
     {"sha": commit["sha"], "force": True})
now = call("GET", f"/repos/{REPO}/git/ref/heads/{BRANCH}")["object"]["sha"]
if now != commit["sha"]:
    raise SystemExit(f"ref did not move: {now[:10]}")
print("updated", BRANCH, "->", commit["sha"])
