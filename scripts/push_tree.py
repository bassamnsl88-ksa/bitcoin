"""push_tree.py — يدفع شجرة كاملة (أو مجلدات) إلى GitHub عبر REST API بلا git.

    python3 scripts/push_tree.py <token> <owner/repo> <branch> <message> [--dry]

- يقرأ كل ملف في الشجرة عدا .git، ملفات المفاتيح، والأرشيفات.
- يرفع blobs، يبني tree واحداً، ينشئ commit على رأس الفرع، ويحدّث المرجع.
"""
import base64
import json
import os
import sys
import time
import urllib.request

TOKEN, REPO, BRANCH, MESSAGE = sys.argv[1:5]
DRY = "--dry" in sys.argv
API = "https://api.github.com"
AUTHOR = {"name": "MR.BASSAM ALI ALNAHDI", "email": "bassamnsl88@gmail.com"}

SKIP_DIRS = {".git", "node_modules", "__pycache__", "_unzipped", "build",
             "guix-build", "ci/scratch", "target", "releases"}
SKIP_FILES = {
    "HD_WALLET.txt", "WIF_KEYS.txt", "KEYS.txt", "KEYBAL.txt", "CANDIDATES.txt",
    "BALANCES.txt", "BURN_KEY.txt", "burn_2009_state.json", "wallet.dat",
}
SKIP_EXT = {".zip", ".gz", ".tar", ".db", ".db-journal", ".pyc", ".o", ".a",
            ".so", ".dylib", ".exe", ".dll", ".xprv", ".wif", ".pem", ".key"}
MAX_BYTES = 40 * 1024 * 1024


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
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read()
            return json.loads(body) if body else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read()[:300].decode(errors="replace")
            if attempt == 3:
                raise SystemExit(f"HTTP {exc.code} {path}: {detail}")
            time.sleep(2 * (attempt + 1))


def wanted():
    out = []
    for root, dirs, files in os.walk("."):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                         and not d.startswith("guix-build-"))
        for f in sorted(files):
            p = os.path.relpath(os.path.join(root, f), ".")
            if f in SKIP_FILES or os.path.splitext(f)[1].lower() in SKIP_EXT:
                continue
            full = os.path.join(root, f)
            if os.path.getsize(full) > MAX_BYTES:
                print("  skip big", p)
                continue
            out.append(p)
    return out


paths = wanted()
print(len(paths), "files")
if DRY:
    for p in paths:
        print(" ", p)
    raise SystemExit(0)

head = call("GET", f"/repos/{REPO}/git/ref/heads/{BRANCH}")
parent = head["object"]["sha"]
base_tree = call("GET", f"/repos/{REPO}/git/commits/{parent}")["tree"]["sha"]
print("parent", parent[:10])

entries = []
for p in paths:
    raw = open(p, "rb").read()
    blob = call("POST", f"/repos/{REPO}/git/blobs",
                {"content": base64.b64encode(raw).decode(), "encoding": "base64"})
    mode = "100755" if (raw.startswith(b"#!") or os.access(p, os.X_OK)) else "100644"
    entries.append({"path": p, "mode": mode, "type": "blob", "sha": blob["sha"]})

# tree واحد لكل المسارات (تُبنى بشكل مسطّح، GitHub يقبلها)
tree = call("POST", f"/repos/{REPO}/git/trees", {"base_tree": base_tree, "tree": entries})
commit = call("POST", f"/repos/{REPO}/git/commits",
              {"message": MESSAGE, "tree": tree["sha"], "parents": [parent],
               "author": AUTHOR, "committer": AUTHOR})
call("PATCH", f"/repos/{REPO}/git/refs/heads/{BRANCH}",
     {"sha": commit["sha"], "force": True})
now = call("GET", f"/repos/{REPO}/git/ref/heads/{BRANCH}")["object"]["sha"]
if now != commit["sha"]:
    raise SystemExit(f"ref did not move: {now[:10]}")
print("commit", commit["sha"])
