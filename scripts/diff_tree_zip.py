"""مقارنة الشجرة الحقيقية بمحتوى zip: ما المفقود فعلاً وما الزائد.

يطبع أعداداً لكل مجلد، ويسرد أول 15 مساراً مفقوداً في src/ و test/ و doc/.
لا يكتب شيئاً — فحص فقط.
"""
import os
import zipfile

ZIP = "bitcoin-master-full-git.zip"
PREFIX = "bitcoin-master/"


def main():
    with zipfile.ZipFile(ZIP) as zf:
        names = [n[len(PREFIX):] for n in zf.namelist()
                 if n.startswith(PREFIX) and not n.endswith("/")]
    zipped = set(names)

    on_disk = set()
    for root, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in {".git", "__pycache__"}]
        for f in files:
            p = os.path.relpath(os.path.join(root, f), ".")
            on_disk.add(p)

    missing = sorted(zipped - on_disk)
    extra = sorted(on_disk - zipped)

    print(f"في الـzip: {len(zipped)}   على القرص: {len(on_disk)}")
    print(f"مفقود من القرص: {len(missing)}   زائد على القرص: {len(extra)}")

    def per_dir(paths):
        agg = {}
        for p in paths:
            top = p.split("/")[0] if "/" in p else "(root)"
            agg[top] = agg.get(top, 0) + 1
        return dict(sorted(agg.items(), key=lambda kv: -kv[1]))

    print("\nمفقود حسب المجلد:", per_dir(missing))
    print("\nزائد حسب المجلد:", per_dir(extra))
    for sub in ("src", "test", "doc", "contrib", "depends"):
        sample = [p for p in missing if p.startswith(sub + "/")][:15]
        if sample:
            print(f"\nأول {len(sample)} مفقود في {sub}/:")
            for p in sample:
                print("  ", p)


if __name__ == "__main__":
    main()
