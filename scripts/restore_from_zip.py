"""استرداد الملفات المفقودة من الـzip المحلي — لا يستبدل أي ملف موجود.

يكتب فقط المسارات الغائبة؛ كل مسار موجود على القرص يُترك كما هو.
يطبع ملخّصاً: عدد المسترد، عدد المتجاوَز، وأي خطأ.
"""
import os
import zipfile

ZIP = "bitcoin-master-full-git.zip"
PREFIX = "bitcoin-master/"


def main():
    restored = skipped = 0
    errors = []
    with zipfile.ZipFile(ZIP) as zf:
        for info in zf.infolist():
            if not info.filename.startswith(PREFIX) or info.filename.endswith("/"):
                continue
            rel = info.filename[len(PREFIX):]
            if rel.startswith(".git/"):
                continue
            if os.path.exists(rel):
                skipped += 1
                continue
            try:
                os.makedirs(os.path.dirname(rel) or ".", exist_ok=True)
                with zf.open(info) as src, open(rel, "wb") as dst:
                    dst.write(src.read())
                restored += 1
            except Exception as exc:  # noqa: BLE001
                errors.append((rel, str(exc)))
    print(f"مسترد: {restored}   موجود مسبقاً (متجاوَز): {skipped}   أخطاء: {len(errors)}")
    for p, e in errors[:10]:
        print("  ERR", p, e)
    return 0 if not errors else 1


if __name__ == "__main__":
    main()
