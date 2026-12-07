"""قياس حجم الملفات المفقودة قبل استردادها من الـzip."""
import os
import zipfile

ZIP = "bitcoin-master-full-git.zip"
PREFIX = "bitcoin-master/"

with zipfile.ZipFile(ZIP) as zf:
    infos = [i for i in zf.infolist()
             if i.filename.startswith(PREFIX) and not i.filename.endswith("/")]

missing = []
for i in infos:
    rel = i.filename[len(PREFIX):]
    if rel.startswith(".git/"):
        continue
    if not os.path.exists(rel):
        missing.append((rel, i.file_size))

total = sum(s for _, s in missing)
print(f"مفقود (بدون .git): {len(missing)} ملفاً، {total/1024/1024:.2f} MiB")
big = sorted(missing, key=lambda kv: -kv[1])[:10]
print("الأكبر:")
for p, s in big:
    print(f"  {s:10d}  {p}")
py = [p for p, _ in missing if p.endswith(".py")]
print(f"منها Python: {len(py)}")
