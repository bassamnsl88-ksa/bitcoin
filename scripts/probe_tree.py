"""فحص حيّ بلا تعديل: هل .git مرئي؟ ما حجم الشجرة؟ ما الملفات المفقودة مقابل الـzip؟"""
import os
import zipfile

print("cwd:", os.getcwd())
print(".git exists:", os.path.exists(".git"))
if os.path.isdir(".git"):
    print("  .git entries:", sorted(os.listdir(".git"))[:12])
print(".git/index exists:", os.path.exists(".git/index"))
print("hookspath cfg:", os.path.exists(".git/config"))

for z in ("bitcoin-master-full-git.zip", "bitcoin-afedb19-master.zip"):
    if not os.path.exists(z):
        print(z, "غائب")
        continue
    print(z, os.path.getsize(z), "bytes")
    try:
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
        print("  entries:", len(names))
        tops = sorted({n.split("/")[0] for n in names if "/" in n})
        print("  top dirs:", tops[:15])
        # عيّنة: هل يوجد src/bitcoin-cli.cpp وقائمة test
        for probe in ("src/bitcoin-cli.cpp", "test/functional/test_runner.py", "doc/release-notes.md"):
            hit = [n for n in names if n.endswith(probe)]
            print("  ", probe, "→", "موجود" if hit else "مفقود")
    except Exception as exc:  # noqa: BLE001
        print("  خطأ:", exc)

# عدّ سريع للملفات في الشجرة الحقيقية
for sub in ("src", "test", "doc", "depends", "contrib", "ci"):
    if not os.path.isdir(sub):
        print(sub, "→ غير موجود")
        continue
    n = 0
    for _root, _dirs, files in os.walk(sub):
        n += len(files)
    print(f"{sub:10s} {n:6d} file")
