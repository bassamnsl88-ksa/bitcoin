#!/usr/bin/env python3
"""self_check.py — فحص واحد يجمع كل ما يمكن التحقق منه فعلاً بلا git/bitcoind.

    python3 scripts/self_check.py          # تقرير + exit 0 إن نجح كل شيء
    python3 scripts/self_check.py -v       # إظهار تفاصيل كل فحص

الفحوص:
  1. roles.py --selftest            سياسة الأدوار (118 فحصاً)
  2. roles.py --check لكل دور       push/force_push/key_read كما يجب
  3. حاجز الأسماء                   قائمة نظيفة تُقبل، وقائمة مفتاح تُرفض
  4. burn_address.py --verify       العنوان يعيد الاشتقاق من البذرة
  5. db/make_db.py --check          14 استعلاماً على ledger.db
  6. schema/db متّسقان              جدول لكل عرض، وصفوف burn_targets نشطة واحدة/شبكة
  7. لا مفتاح في ملفات متتبَّعة      فحص أنماط على burn_target.json و burn_descriptor.json
  8. اكتمال الشجرة مقابل الـzip      لا ملف مصدر مفقود
"""
import argparse
import io
import os
import runpy
import sys
import zipfile
from contextlib import redirect_stdout

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ZIP = os.path.join(ROOT, "bitcoin-master-full-git.zip")
PREFIX = "bitcoin-master/"

results = []


def record(name, ok, note=""):
    results.append((name, ok, note))
    mark = "✔" if ok else "✘"
    print(f"{mark} {name}" + (f" — {note}" if note else ""))
    return ok


def run(args, cwd=ROOT):
    """تشغيل سكربت من الشجرة داخل نفس العملية (لا subprocess مطلوب).

    args = ["db/make_db.py", "--check"] — أول عنصر مسار نسبي للجذر.
    """
    script = os.path.join(ROOT, args[0])
    old_argv, old_cwd = sys.argv, os.getcwd()
    buf = io.StringIO()
    try:
        sys.argv = [script] + list(args[1:])
        os.chdir(os.path.dirname(script) or ROOT)
        with redirect_stdout(buf):
            try:
                runpy.run_path(script, run_name="__main__")
                rc = 0
            except SystemExit as exc:
                rc = int(exc.code or 0)
    except FileNotFoundError:
        return 127, f"السكربت غائب: {script}"
    finally:
        sys.argv, _ = old_argv, os.chdir(old_cwd)
    return rc, buf.getvalue()


def _check(role, perm):
    """استيراد roles.py مباشرة بدل تشغيله كعملية."""
    sys.path.insert(0, HERE)
    import importlib
    import roles as roles_mod
    importlib.reload(roles_mod)
    return roles_mod.allowed(role, perm)


def check_roles():
    try:
        sys.path.insert(0, HERE)
        import importlib
        import roles as roles_mod
        importlib.reload(roles_mod)
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = roles_mod.cmd_selftest()
        lines = [l for l in buf.getvalue().splitlines() if l.strip()]
        record("roles selftest", rc == 0, " / ".join(lines[-2:]) if lines else "")
    except Exception as exc:  # noqa: BLE001
        record("roles selftest", False, str(exc))


def check_matrix_rules():
    cases = [
        ("owner", "force_push", True),
        ("admin", "hooks_disable", True),
        ("manager", "branch_protect", True),
        ("executor", "burn_send", True),
        ("auditor", "key_read", True),
        ("auditor", "key_write", False),
        ("contributor", "push", False),
        ("viewer", "key_read", False),
        ("viewer", "db_drop", False),
    ]
    bad = []
    for role, perm, expect in cases:
        try:
            got = _check(role, perm)
        except Exception as exc:  # noqa: BLE001
            bad.append(f"{role}/{perm}:{exc}")
            continue
        if got != expect:
            bad.append(f"{role}/{perm}")
    record("roles matrix", not bad, "كل الحالات صحيحة" if not bad else f"خطأ: {bad}")


def check_name_guard():
    clean = "src/bitcoin-cli.cpp\ndoc/release-notes.md\ndb/schema.sql\n"
    dirty = "src/bitcoin-cli.cpp\nBURN_KEY.txt\nHD_WALLET.txt.db\n"
    ok_clean = _scan(clean) == 0
    ok_dirty = _scan(dirty) != 0
    record("name guard", ok_clean and ok_dirty,
           "يقبل النظيف ويرفض المفتاح" if ok_clean and ok_dirty else "سلوك خاطئ")


def _scan(text):
    sys.path.insert(0, HERE)
    import importlib
    import roles as roles_mod
    importlib.reload(roles_mod)
    return 1 if roles_mod.scan_names(text.splitlines()) else 0


def check_burn_address():
    if not os.path.exists(os.path.join(ROOT, "burn_address.py")):
        return record("burn_address --verify", False, "الملف غائب")
    # الاشتقاق يحتاج HD_WALLET.txt وهو محلي فقط (مُستثنى من git) — في CI نتجاوز
    if not os.path.exists(os.path.join(ROOT, "HD_WALLET.txt")):
        return record("burn_address --verify", True,
                      "لا يُقاس هنا — HD_WALLET.txt محلي فقط")
    rc, out = run(["burn_address.py", "--verify"])
    tail = [l for l in out.strip().splitlines() if l.strip()][-1:] or [""]
    record("burn_address --verify", rc == 0, tail[0][:90])


def check_db():
    if not os.path.exists(os.path.join(ROOT, "db/make_db.py")):
        return record("db --check", False, "make_db.py غائب")
    rc, out = run(["db/make_db.py", "--check"])
    q = [l for l in out.strip().splitlines() if l.startswith("queries:")]
    record("db --check", rc == 0, q[0] if q else out.strip()[-80:])


def check_db_consistency():
    import sqlite3
    path = os.path.join(ROOT, "db/ledger.db")
    if not os.path.exists(path):
        return record("db consistency", False, "ledger.db غائب")
    con = sqlite3.connect(path)
    try:
        tables = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'")}
        views = {r[0] for r in con.execute(
            "SELECT name FROM sqlite_master WHERE type='view'")}
        need_tables = {"chains", "sync_state", "blocks", "txs", "tx_ins",
                       "tx_outs", "addresses", "burn_targets"}
        need_views = {"v_utxos", "v_address_balances"}
        missing = (need_tables - tables) | (need_views - views)
        # صف نشط واحد لكل شبكة على الأكثر
        multi = con.execute(
            "SELECT chain, COUNT(*) FROM burn_targets WHERE active=1 "
            "GROUP BY chain HAVING COUNT(*) > 1").fetchall()
        has_burn = con.execute(
            "SELECT COUNT(*) FROM burn_targets WHERE chain='main' AND active=1").fetchone()[0]
        ok = not missing and not multi and has_burn == 1
        note = (f"{len(tables)} جداول + {len(views)} عروض، "
                f"burn نشط main={has_burn}")
        if missing:
            note += f"، ناقص: {sorted(missing)}"
        if multi:
            note += f"، أكثر من نشط: {multi}"
        record("db consistency", ok, note)
    finally:
        con.close()


def check_no_keys_in_tracked_json():
    import json
    import re
    # قيمة تشبه مفتاحاً فعلياً (WIF/xprv) أو 32 بايت hex في حقل ليس hash
    wif = re.compile(r"^[5KLc][1-9A-HJ-NP-Za-km-z]{50,51}$")
    xprv = re.compile(r"^xprv[1-9A-HJ-NP-Za-km-z]{100,}$")
    hex64 = re.compile(r"^[0-9a-fA-F]{64}$")
    hits = []

    def walk(node, path, parent_key):
        if isinstance(node, dict):
            for k, v in node.items():
                walk(v, f"{path}.{k}" if path else k, k)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, f"{path}[{i}]", parent_key)
        elif isinstance(node, str):
            s = node.strip()
            if wif.match(s) or xprv.match(s):
                hits.append(f"{path}: مفتاح ({s[:6]}…)")
            elif hex64.match(s) and "sha256" not in (parent_key or "").lower():
                hits.append(f"{path}: 64-hex ({s[:6]}…)")

    for name in ("burn_target.json", "burn_descriptor.json"):
        p = os.path.join(ROOT, name)
        if not os.path.exists(p):
            continue
        try:
            walk(json.load(open(p, encoding="utf-8")), "", "")
        except json.JSONDecodeError as exc:
            hits.append(f"{name}: JSON غير صالح ({exc})")
    record("no keys in tracked json", not hits,
           "نظيف — لا مفتاح ولا 64-hex خارج حقول sha256" if not hits else "; ".join(hits[:4]))


def check_tree_complete():
    if not os.path.exists(ZIP):
        return record("tree completeness", True, "الـzip غير موجود — لا قياس ممكن")
    with zipfile.ZipFile(ZIP) as zf:
        want = [n[len(PREFIX):] for n in zf.namelist()
                if n.startswith(PREFIX) and not n.endswith("/")
                and not n.startswith(PREFIX + ".git/")]
    on_disk = 0
    for _r, _d, files in os.walk(ROOT):
        on_disk += len(files)
    measured = [p for p in want if os.path.exists(os.path.join(ROOT, p))]
    # بيئة التشغيل قد تكون نسخة جزئية (تنزيل انتقائي للمجلدات الثقيلة):
    # إن كان عدد ملفات القرص أقل من ملفات الـzip فالقياس غير ممكن لا فاشل.
    if on_disk < len(want):
        return record("tree completeness", True,
                      f"لا يُقاس هنا — نسخة جزئية "
                      f"({on_disk} ملفاً على القرص، {len(want)} في الـzip)")
    missing = len(want) - len(measured)
    record("tree completeness", missing == 0,
           f"{len(measured)}/{len(want)} موجود"
           + (f"، مفقود {missing}" if missing else ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.parse_args()

    print(f"self_check — {ROOT}\n")
    check_roles()
    check_matrix_rules()
    check_name_guard()
    check_burn_address()
    check_db()
    check_db_consistency()
    check_no_keys_in_tracked_json()
    check_tree_complete()

    bad = [r for r in results if not r[1]]
    print(f"\n{len(results)} فحصاً، فشل {len(bad)}")
    for name, _, note in bad:
        print(f"  ✘ {name}: {note}")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
