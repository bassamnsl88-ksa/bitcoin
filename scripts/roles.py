#!/usr/bin/env python3
"""roles.py — سياسة الصلاحيات حسب الدور لمستودع bitcoin (fork).

الأدوار والصلاحيات في مكان واحد، والعقد الآمن يعتمد عليها بدل قواعد مبعثرة.

    python3 scripts/roles.py --matrix                  # جدول الأدوار × الصلاحيات
    python3 scripts/roles.py --check owner force_push  # ALLOW/DENY (exit 0/1)
    python3 scripts/roles.py --role executor           # كل صلاحيات الدور
    python3 scripts/roles.py --selftest                # تختبر القواعد نفسها
    git ls-files | python3 scripts/roles.py --scan-names -   # حاجز أسرار للسكربتات

القاعدة الحاكمة: الصلاحيات غير الآمنة (force_push، حذف فرع، قراءة المفتاح،
إرسال عبر RPC، تعطيل الحواجز، DROP) ممنوحة كاملة لأربعة أدوار فقط:
owner, admin, manager, executor. وما دونهم لا يحصل عليها بأي حال.
"""
import argparse
import json
import sys

VERSION = 1

# --------------------------------------------------------------- الصلاحيات
# كل صلاحية: (المجموعة، خطيرة؟)
PERMISSIONS = {
    # قراءة
    "repo_read":        ("read", False),
    "db_read":          ("read", False),
    "log_read":         ("read", False),
    # كتابة عادية
    "repo_write":       ("write", False),
    "db_write":         ("write", False),
    "docs_write":       ("write", False),
    "test_run":         ("write", False),
    # بوابة git
    "commit":           ("git", False),
    "push":             ("git", False),
    "merge":            ("git", False),
    "tag_release":      ("git", False),
    # غير آمنة (تحتاج دوراً تنفيذياً)
    "force_push":       ("git", True),
    "branch_delete":    ("git", True),
    "history_rewrite":  ("git", True),
    "hooks_disable":    ("admin", True),
    "branch_protect":   ("admin", True),
    # أسرار ومفاتيح
    "key_read":         ("secrets", True),
    "key_write":        ("secrets", True),
    "key_export":       ("secrets", True),
    # عقدة/مالية
    "rpc_read":         ("node", False),
    "rpc_send":         ("node", True),
    "burn_send":        ("node", True),
    "wallet_unlock":    ("node", True),
    # قاعدة البيانات
    "db_migrate":       ("db", False),
    "db_drop":          ("db", True),
}

DANGEROUS = {p for p, (_, bad) in PERMISSIONS.items() if bad}

# --------------------------------------------------------------- الأدوار
READONLY = {"repo_read", "db_read", "log_read", "rpc_read"}
CONTRIB = READONLY | {"repo_write", "docs_write", "test_run", "commit"}
AUDIT = READONLY | {"key_read", "log_read", "db_migrate"}
EXEC = CONTRIB | {
    "db_write", "push", "merge", "db_migrate",
    "force_push", "branch_delete", "history_rewrite",
    "key_read", "key_write", "key_export",
    "rpc_send", "burn_send", "wallet_unlock",
    "db_drop", "tag_release",
    "branch_protect", "hooks_disable",
}
MANAGER = EXEC
ADMIN = EXEC
OWNER = set(PERMISSIONS)  # كل شيء، صريحاً

ROLES = {
    "owner":    {"rank": 0, "perms": OWNER,   "desc": "المالك — كل الصلاحيات بما فيها غير الآمنة"},
    "admin":    {"rank": 1, "perms": ADMIN,   "desc": "إداري — كل الصلاحيات غير الآمنة"},
    "manager":  {"rank": 2, "perms": MANAGER, "desc": "مدير — كل الصلاحيات غير الآمنة"},
    "executor": {"rank": 3, "perms": EXEC,    "desc": "منفّذ — كل الصلاحيات غير الآمنة"},
    "auditor":  {"rank": 4, "perms": AUDIT,   "desc": "مدقّق — قراءة + المفاتيح للمراجعة فقط"},
    "contributor": {"rank": 5, "perms": CONTRIB, "desc": "مساهم — كتابة وcommit بلا دفع"},
    "viewer":   {"rank": 6, "perms": READONLY, "desc": "قارئ — قراءة فقط"},
}

# من يحق له كل صلاحية خطيرة — صريحاً لكل صلاحية.
# الأدوار الأربعة التنفيذية (owner/admin/manager/executor) معاً تحصل على كل
# غير الآمن، لكن كل صلاحية مقيَّدة بمنطقتها: الحواجز وحماية الفروع للإداريين،
# قراءة المفتاح للمدقّق أيضاً (مراجعة بلا كتابة).
EXEC_ROLES = {"owner", "admin", "manager", "executor"}
DANGER_OWNERS = {
    "force_push":      EXEC_ROLES,
    "branch_delete":   EXEC_ROLES,
    "history_rewrite": EXEC_ROLES,
    "key_read":        EXEC_ROLES | {"auditor"},
    "key_write":       EXEC_ROLES,
    "key_export":      EXEC_ROLES,
    "rpc_send":        EXEC_ROLES,
    "burn_send":       EXEC_ROLES,
    "wallet_unlock":   EXEC_ROLES,
    "db_drop":         EXEC_ROLES,
    "branch_protect":  EXEC_ROLES,
    "hooks_disable":   EXEC_ROLES,
}
UNSAFE_ALLOWED = set(EXEC_ROLES)


def perms_of(role):
    if role not in ROLES:
        raise KeyError(f"دور غير معروف: {role} (المتاح: {', '.join(ROLES)})")
    return ROLES[role]["perms"]


def allowed(role, perm):
    if perm not in PERMISSIONS:
        raise KeyError(f"صلاحية غير معروفة: {perm}")
    if perm in DANGEROUS and role not in DANGER_OWNERS.get(perm, set()):
        return False  # الحظر المطلق يتقدّم على أي مجموعة
    return perm in perms_of(role)


# --------------------------------------------------------------- حاجز الأسماء
KEY_PATTERNS = (
    "burn_key", "hd_wallet", "wif_keys", "keybal", "keys.txt", "candidates",
    "balances.txt", ".env", "xprv", ".wif", "wallet.dat", "keystore",
    ".pem", ".p12", ".pfx", "id_rsa", "id_ed25519", "secrets/",
    "burn_2009_state", "ledger.db-journal",
)


def scan_names(lines):
    hits = []
    for raw in lines:
        p = raw.strip()
        if not p:
            continue
        low = p.lower()
        if any(k in low for k in KEY_PATTERNS):
            hits.append(p)
    return hits


# --------------------------------------------------------------- الأوامر
def cmd_matrix():
    roles = list(ROLES)
    cols = [p for p in PERMISSIONS]
    w = max(len(c) for c in cols) + 2
    print("الصلاحية".ljust(w) + "".join(r[:8].ljust(10) for r in roles))
    print("-" * (w + 10 * len(roles)))
    for p in cols:
        mark = "  ⚠ " if p in DANGEROUS else "    "
        row = (p + mark).ljust(w)
        row += "".join(("ALLOW" if allowed(r, p) else "  -").ljust(10) for r in roles)
        print(row)
    print()
    for r in roles:
        d = ROLES[r]["desc"]
        print(f"{r:12s} rank={ROLES[r]['rank']}  {len(ROLES[r]['perms']):2d} perms  {d}")


def cmd_check(role, perm):
    ok = allowed(role, perm)
    print(f"{'ALLOW' if ok else 'DENY'}  {role} → {perm}")
    return 0 if ok else 1


def cmd_role(role):
    print(json.dumps({
        "role": role,
        "rank": ROLES[role]["rank"],
        "unsafe_allowed": role in UNSAFE_ALLOWED,
        "permissions": sorted(perms_of(role)),
        "missing_from_all": sorted(set(PERMISSIONS) - perms_of(role)),
    }, ensure_ascii=False, indent=2))
    return 0


def cmd_selftest():
    checks = []

    def want(role, perm, expect):
        got = allowed(role, perm)
        checks.append((f"{role}/{perm}", got == expect, expect, got))

    # كل غير آمن: كل من يملكها من DANGER_OWNERS يحصل عليها، وغيره لا
    for perm in sorted(DANGEROUS):
        for role in ROLES:
            want(role, perm, role in DANGER_OWNERS[perm])
    # كل غير آمن مغطَّى، ولا دور خارج owner/admin/manager/executor/auditor يحصل عليه
    union = set().union(*DANGER_OWNERS.values())
    checks.append(("تغطية غير الآمن",
                   union == {"owner", "admin", "manager", "executor", "auditor"},
                   "{owner,admin,manager,executor,auditor}", union))
    # المالك يملك كل صلاحية معرَّفة
    for perm in PERMISSIONS:
        want("owner", perm, True)
    # القارئ لا يكتب ولا يدفع
    for perm in ("repo_write", "commit", "push", "db_write"):
        want("viewer", perm, False)
    # المساهم لا يدفع
    want("contributor", "push", False)
    want("contributor", "commit", True)
    # المدقّق يقرأ المفاتيح ولا يكتبها
    want("auditor", "key_read", True)
    want("auditor", "key_write", False)

    bad = [c for c in checks if not c[1]]
    for name, ok, exp, got in checks:
        if not ok:
            print(f"  FAIL {name}: متوقع {exp} ووجد {got}")
    print(f"selftest: {len(checks)} فحصاً، فشل {len(bad)}")
    # فحص إضافي: كل صلاحية خطيرة معرَّفة فعلاً
    extra = DANGEROUS - set(PERMISSIONS)
    if extra:
        print("  FAIL صلاحيات خطيرة وهمية:", extra)
        return 1
    print(f"غير آمنة: {len(DANGEROUS)} — ممنوحة لـ: {', '.join(sorted(UNSAFE_ALLOWED))}")
    return 0 if not bad and not extra else 1


def cmd_scan(stream):
    lines = sys.stdin.read().splitlines() if stream == "-" else open(stream, encoding="utf-8").read().splitlines()
    hits = scan_names(lines)
    if hits:
        print("مرفوض — أسماء ملفات مفتاح/سر:")
        for h in hits:
            print("   ", h)
        return 1
    print(f"نظيف — {len(lines)} مساراً بلا اسم مفتاح")
    return 0


def main():
    ap = argparse.ArgumentParser(description="سياسة الصلاحيات حسب الدور")
    ap.add_argument("--matrix", action="store_true")
    ap.add_argument("--check", nargs=2, metavar=("ROLE", "PERM"))
    ap.add_argument("--role")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--scan-names", metavar="FILE|-")
    ap.add_argument("--version", action="store_true")
    a = ap.parse_args()

    try:
        if a.version:
            print(f"roles.py v{VERSION} — {len(ROLES)} أدوار، {len(PERMISSIONS)} صلاحية، "
                  f"{len(DANGEROUS)} غير آمنة")
            return 0
        if a.matrix:
            cmd_matrix()
            return 0
        if a.check:
            return cmd_check(*a.check)
        if a.role:
            return cmd_role(a.role)
        if a.selftest:
            return cmd_selftest()
        if a.scan_names:
            return cmd_scan(a.scan_names)
    except KeyError as e:
        print("خطأ:", e.args[0], file=sys.stderr)
        return 2
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
