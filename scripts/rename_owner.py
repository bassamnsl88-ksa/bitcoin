import os, sys

OLD = "bassamnsl88-ksa"
NEW = "bassamnsl88"
SKIP_DIRS = {".git", "node_modules", "__pycache__", "_unzipped"}
SKIP_EXT = {".zip", ".db", ".db-journal", ".pyc", ".png", ".jpg", ".jpeg", ".gz"}
SKIP_FILES = {
    "rename_owner.py",
    # ملفات المفاتيح: لا تُعدَّل آلياً ولا تُرفع
    "HD_WALLET.txt", "WIF_KEYS.txt", "KEYS.txt", "KEYBAL.txt",
    "CANDIDATES.txt", "BALANCES.txt", "BURN_KEY.txt",
}
dry = "--apply" not in sys.argv

changed = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    for f in files:
        p = os.path.relpath(os.path.join(root, f), ".")
        if os.path.splitext(f)[1].lower() in SKIP_EXT or f in SKIP_FILES:
            continue
        if not p.startswith((".github", "scripts", ".githooks", "doc", "src", "db", "bassam")) \
           and "/" in p:
            pass  # still scan everything; the walk covers it
        try:
            data = open(p, "rb").read()
        except OSError:
            continue
        if b"\0" in data or OLD.encode() not in data:
            continue
        n = data.count(OLD.encode())
        changed.append((p, n))
        if not dry:
            open(p, "wb").write(data.replace(OLD.encode(), NEW.encode()))

for p, n in changed:
    print(f"{n:3d}  {p}")
print(f"\n{len(changed)} files, {sum(n for _, n in changed)} occurrences — "
      + ("dry run" if dry else "APPLIED"))
