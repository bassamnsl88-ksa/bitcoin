# db/ — قاعدة بيانات العقدة (Bitcoin Core)

نفس نمط `usdt-rescue-contract/db`: ثلاثة ملفات أساسية.

| الملف | الوظيفة |
|---|---|
| `schema.sql` | الجداول: `chains`, `sync_state`, `blocks`, `txs`, `tx_ins`, `tx_outs`, `addresses`, `burn_targets` + عروض UTXO والأرصدة |
| `queries.sql` | 14 استعلامًا (أرصدة بالساتوشي، fee rate، UTXO، أنواع العناوين، mempool، عنوان الحرق…) |
| `make_db.py` | يبني `ledger.db` ويشغّل السكيما، مع صفوف تجريبية بشكل استجابات `getblock`/`getrawtransaction` |
| `ledger.db` | SQLite جاهز (5 شبكات بينها testnet3، بلوك 840000، 8 معاملات، 15 مخرجًا، عنوان الحرق) |

```bash
python db/make_db.py            # بناء + بيانات تجريبية
python db/make_db.py --empty    # سكيما فقط
python db/make_db.py --check    # تنفيذ كل استعلامات queries.sql
```

## عنوان الحرق الخاص بالمالك

العنوان الصفري `1111111111111111111114oLvT2` استُبدل بعنوان يملك المالك مفتاحه:

| الشبكة | العنوان | المسار |
|---|---|---|
| main | `bc1q4z4rx6yn938xgcvgs0zv7949uvcfqf0kpxqtre` | `m/84'/0'/1237'/0/0` |
| testnet3 | `tb1qdfj0pey5q6c6p4zsmsata988q6suhxu4908mn7` | `m/84'/1'/1237'/0/0` |

- يُشتق بـ`python3 burn_address.py` من إنتروبيا `HD_WALLET.txt`، ويكتب
  `burn_target.json` (عنوان/سكربت/أمر — بلا مفاتيح) و`BURN_KEY.txt` (المفتاح، محلي).
- `make_db.py` يحمّل `burn_target.json` إلى جدول `burn_targets` ويُعلّم صفًا واحدًا
  فقط كـ`active` لكل شبكة؛ الاستعلام رقم 13 يقرأه.
- `burn_scan_2009.py` يقرو العنوان من الجدول تلقائيًا بدل العنوان الصفري.
- فرق جوهري: العنوان الصفري لا مفتاح له فالإرسال إليه حرق مؤبد لا رجعة فيه؛ هذا
  العنوان مفتاحه عندك، فالإرسال إليه تحويل إلى عنوان لا تُنفق منه — قابل للاسترجاع
  بمفتاحه. الأمر: `bitcoin-cli -rpcwallet=bassam sendtoaddress <burn-address> <amount>`.

## قرارات مبنية على هذا المستودع

- أسماء الشبكات من `src/chainparamsbase.cpp`: `main`, `testnet3`, `testnet4`, `signet`,
  `regtest` — ومعها منافذ RPC وP2P نفسها (8332/8333، 18332/18333، 48332/48333،
  38332/38333، 18443/18444) محفوظة في `chains.rpc_port` و`chains.p2p_port`.
- الترقية سلسة: `make_db.py` يضيف أعمدة المنافذ إلى قاعدة قديمة تلقائيًا
  (`migrate()`)، فلا تحتاج إلى حذف `ledger.db` وإعادة البناء.
- كل القيم بالساتوشي كأعداد صحيحة (حد 2.1e15 ساتوشي داخل 64-bit بلا مشكلة)؛
  التحويل إلى BTC يتم بصيغة `printf('%.8f', sats/1e8)` عند العرض فقط.
- `spent_by_txid` هو الرابط بين مخرج مُنفق والصف الذي أنفقه، وعليه يقوم عرض
  `v_utxos` — أي أن مجموعة UTXO عندك قابلة للاستعلام دون إعادة حساب.
- لا توجد هنا ملفات `bitcoin.conf` ولا `.env`؛ إعداد العقدة يمرّ عبر
  `bitcoin.conf` و`-includeconf` الموثّقة في `doc/`، والمتغيرات لا تُقرأ تلقائيًا.
