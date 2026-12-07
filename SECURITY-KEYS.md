# الأمن والمفاتيح — bitcoin (fork)

المالك: **MR.BASSAM ALI ALNAHDI** — `@bassamnsl88` — bassamnsl88@gmail.com

## أين تعيش المفاتيح الآن — والحقيقة عنها

ملفات المفاتيح موجودة **في جذر الشجرة على القرص** لا في `.secrets/`:

| الملف | المحتوى | الحالة في git |
|---|---|---|
| `HD_WALLET.txt` | إنتروبيا المحفظة | مُدرج في `.gitignore` |
| `BURN_KEY.txt` | المفتاح الخاص لعنوان الحرق | مُدرج في `.gitignore` |
| `WIF_KEYS.txt`, `KEYS.txt`, `KEYBAL.txt`, `CANDIDATES.txt`, `BALANCES.txt` | مفاتيح/أرصدة مكتشَفة | مُدرجة في `.gitignore` |
| `burn_target.json`, `burn_descriptor.json` | عنوان وسكربت وdescriptor — **بلا مفاتيح** | متتبَّع (مقصود) |

فحص السجل: `git show <commit>:BURN_KEY.txt` على آخر commit يعدّل الملف يعيد
**محتوى فارغاً** — أي أن الملف لم يُرفع قطّ. تحقّق من ذلك دورياً بالأمر:

```sh
git log --oneline --all -- BURN_KEY.txt HD_WALLET.txt WIF_KEYS.txt
git log --all --format=%H --diff-filter=A -- '*KEY*' '*WALLET*' | head
```

## الصلاحيات حسب الدور

السياسة كلها في ملف واحد: `scripts/roles.py`.

```sh
python3 scripts/roles.py --matrix                    # 25 صلاحية × 7 أدوار
python3 scripts/roles.py --selftest                  # 118 فحصاً
python3 scripts/roles.py --check owner force_push    # ALLOW
python3 scripts/roles.py --check viewer key_read     # DENY
```

| الدور | الرتبة | غير الآمنة (force_push، حذف فرع، إعادة كتابة السجل، قراءة/كتابة/تصدير المفتاح، إرسال RPC، burn، فتح المحفظة، DROP، حماية الفروع، تعطيل الحواجز) |
|---|---|---|
| `owner` | 0 | ✅ كلها (25/25) |
| `admin` | 1 | ✅ كلها |
| `manager` | 2 | ✅ كلها |
| `executor` | 3 | ✅ كلها |
| `auditor` | 4 | قراءة المفتاح فقط (بلا كتابة/تصدير)، بلا دفع |
| `contributor` | 5 | ❌ لا شيء منها |
| `viewer` | 6 | ❌ لا شيء منها |

الحظر مطلق: `viewer` لا يحصل على صلاحية خطيرة حتى لو أُضيفت لمجموعته — الشرط
في `allowed()` يفحص `DANGER_OWNERS` قبل المجموعة.

## الحواجز المحلية

```sh
git config core.hooksPath .githooks
chmod +x .githooks/pre-commit .githooks/commit-msg .githooks/pre-push
```

| الحاجز | يرفض |
|---|---|
| `pre-commit` | هوية لا تطابق `git config user.*`؛ اسم ملف مفتاح (يقرّره `roles.py`); PEM/xprv/WIF/64-hex بجوار كلمة مفتاح |
| `commit-msg` | رسالة ليست `type(scope): subject` أو أطول من 72 حرفاً |
| `pre-push` | دور بلا `push`; `--force` بدور بلا `force_push`; مفتاح متتبَّع; commit بهوية أجنبية (`ALLOW_FOREIGN_AUTHORS=1` للتجاوز) |

## الأوامر غير الآمنة — لمستخدمي الأدوار الأربعة

كلها تمرّ بالدور أولاً. لا مفتاح على سطر الأوامر أبداً.

```sh
ROLE=executor python3 scripts/roles.py --check executor force_push && git push --force
ROLE=manager  git push origin --delete <branch>
ROLE=admin    git config --unset core.hooksPath        # تعطيل الحواجز — للتشخيص فقط
ROLE=executor bitcoin-cli -rpcwallet=bassam sendtoaddress <burn-address> <amount>
ROLE=executor sqlite3 db/ledger.db "DROP TABLE txs;"   # مدمّر
```

`burn_send`/`wallet_unlock` لا تُنفَّذ من التطبيق: لا يوجد `bitcoind` ولا محفظة
مفتوحة هنا، والناتج سيُطلب منك لصق مفتاح — مرفوض.

## إن تسرّب مفتاح

1. انقل الأموال إلى عنوان جديد أولاً (المفتاح المسرَّب محروق).
2. `git filter-repo --path BURN_KEY.txt --path HD_WALLET.txt --invert-paths` ثم force-push.
3. أبطِل أي token أو مفاتيح RPC استُخدمت في نفس الفترة.
