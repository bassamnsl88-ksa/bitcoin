"""هل التغيير في الملفات المتتبَّعة ناتج عن استردادي من الـzip؟ مقارنة بايتية."""
import os
import zipfile

ZIP = "bitcoin-master-full-git.zip"
PREFIX = "bitcoin-master/"
files = """test/functional/feature_blocksxor.py
test/functional/rpc_psbt.py
test/functional/test_framework/util.py
test/lint/check-doc.py""".split()

with zipfile.ZipFile(ZIP) as zf:
    for rel in files:
        name = PREFIX + rel
        if name not in zf.namelist():
            print(rel, "غير موجود في الـzip")
            continue
        zbytes = zf.read(name)
        dbytes = open(rel, "rb").read()
        print(f"{rel}: zip={len(zbytes)} disk={len(dbytes)} متطابق={zbytes == dbytes}")
        if zbytes != dbytes:
            print("   أول اختلاف:", zbytes[:60], "||", dbytes[:60])
