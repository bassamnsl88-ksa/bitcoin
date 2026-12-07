#!/usr/bin/env python3
"""Build db/ledger.db for the Bitcoin Core tree.

    python db/make_db.py            # create/upgrade + seed demo rows
    python db/make_db.py --empty    # schema only
    python db/make_db.py --check    # run every statement in queries.sql

Standard library only (sqlite3). Values are sats as INTEGER; BTC/float only for
display. Chain names follow src/chainparamsbase.cpp (main, testnet3, testnet4,
signet, regtest) and the RPC ports follow the same file, so rows line up with
what bitcoind -chain=<name> reports.
"""
import argparse
import pathlib
import sqlite3
import sys

HERE = pathlib.Path(__file__).resolve().parent
DB_PATH = HERE / "ledger.db"
SCHEMA = HERE / "schema.sql"
QUERIES = HERE / "queries.sql"

GENESIS = {
    "main": "000000000019d6689c085ae165831e934ff763ae46a2a6c172b3f1b60a8ce26f",
    "testnet3": "000000000933ea01ad0ee984209779baaec3ced90fa3f408719526f8d77f4943",
    "testnet4": "00000000da84f2bafbbc53dee25a72ae507ff4914b867c565be350b0da8bf043",
    "signet": "00000008819873e925422c1ff0f99f7cc9bbb232af63a077a480a3633bee1ef6",
    "regtest": "0f9188f13cb7b2c71f2a335e3a4fc328bf5beb436012afca590b1a11466e2206",
}

# chain, rpc_port, p2p_port, node_version, protocol_version
# (ports exactly as src/chainparamsbase.cpp: 8332, 18332, 48332, 38332, 18443)
CHAINS = [
    ("main",     8332,  8333,  "Bitcoin Core v31.3.0", 70016),
    ("testnet3", 18332, 18333, "Bitcoin Core v31.3.0", 70016),
    ("testnet4", 48332, 48333, "Bitcoin Core v31.3.0", 70016),
    ("signet",   38332, 38333, "Bitcoin Core v31.3.0", 70016),
    ("regtest",  18443, 18444, "Bitcoin Core v31.3.0", 70016),
]

# chain, height, hash, prev, nTime, bits, n_tx, size, weight
SEED_BLOCKS = [
    ("main", 840000, "0" * 8 + "a" * 56, "0" * 8 + "9" * 56,
     1713571767, "17034219", 3050, 1742123, 3992812),          # halving block
    ("main", 840001, "0" * 8 + "b" * 56, "0" * 8 + "a" * 56,
     1713572365, "17034219", 2411, 1467802, 3993120),
    ("main", 845000, "0" * 8 + "c" * 56, "0" * 8 + "d" * 56,
     1716890000, "17034219", 3102, 1782002, 3992880),
    ("testnet4", 60000, "0" * 8 + "e" * 56, "0" * 8 + "f" * 56,
     1728000000, "1d00ffff", 120, 61000, 240000),
    ("signet", 200000, "0" * 8 + "1" * 56, "0" * 8 + "2" * 56,
     1728100000, "1e0377ae", 8, 4200, 16800),
    ("regtest", 150, "0" * 8 + "3" * 56, "0" * 8 + "4" * 56,
     1728200000, "207fffff", 1, None, None),
]

# chain, txid, height, time, idx, version, locktime, n_vin, n_vout, total_out, size, vsize, weight, fee, coinbase
SEED_TXS = [
    ("main", "a" * 64, 840000, 1713571767, 0, 2, 0, 1, 1,
     312500000, 268, 164, 656, None, 1),                         # coinbase, 3.125 BTC + fees
    ("main", "b" * 64, 840000, 1713571767, 1, 2, 840000, 2, 2,
     150000000, 480, 260, 1040, 12000, 0),                       # 1.5 BTC, 12000 sat fee
    ("main", "c" * 64, 840001, 1713572365, 0, 2, 0, 1, 1,
     312500000, 265, 162, 648, None, 1),
    ("main", "d" * 64, 840001, 1713572365, 1, 2, 840001, 1, 3,
     200000000, 610, 320, 1280, 22000, 0),                       # 2 BTC split over 3 outputs
    ("main", "e" * 64, None, None, None, 2, 0, 1, 2,             # mempool row
     75000000, 300, 180, 720, 5000, 0),
    ("testnet4", "f" * 64, 60000, 1728000000, 1, 2, 60000, 1, 1, 1000000, 220, 110, 440, 400, 0),
    ("signet", "1" * 64, 200000, 1728100000, 1, 2, 0, 1, 1, 500000, 200, 100, 400, 300, 0),
    ("regtest", "2" * 64, 150, 1728200000, 1, 2, 0, 1, 1, 100000000, 190, 110, 440, 0, 0),
]

# chain, txid, n, prev_txid, prev_vout, address, script_type, value, witness_items
SEED_INS = [
    ("main", "b" * 64, 0, "9" * 64, 0, "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4",
     "p2wpkh", 80000000, 2),
    ("main", "b" * 64, 1, "8" * 64, 1, "bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297",
     "p2tr", 72000000, 1),
    ("main", "d" * 64, 0, "7" * 64, 0, "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy",
     "p2sh", 224000000, 2),
    ("main", "e" * 64, 0, "6" * 64, 2, "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2",
     "p2pkh", 75100000, 0),
    ("testnet4", "f" * 64, 0, "5" * 64, 0, "tb1q9s3f0w6x7l4ve8kq2dp0ysn5hr8mztc6gj4adq",
     "p2wpkh", 1000400, 2),
    ("signet", "1" * 64, 0, "4" * 64, 0, "tb1q4md7eu0y2xkq8aws6r5ndzu3jc9hvp0t6lqf8w",
     "p2wpkh", 500300, 2),
    ("regtest", "2" * 64, 0, "3" * 64, 0, "bcrt1q3z0cv2u7le6wg8xnqjf5rm9kdy4hsat2px7wqe",
     "p2wpkh", 100000000, 2),
]

# chain, txid, n, value, address, script_type, script_pubkey, spent_by, spent_height
SEED_OUTS = [
    # coinbase of block 840000 pays the miner's P2TR address
    ("main", "a" * 64, 0, 312500000,
     "bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297", "p2tr",
     "5120" + "11" * 32, "c" * 64, 840001),
    ("main", "b" * 64, 0, 50000000, "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", "p2wpkh",
     "0014" + "22" * 20, None, None),
    ("main", "b" * 64, 1, 100000000, "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy", "p2sh",
     "a914" + "33" * 20 + "87", None, None),
    ("main", "c" * 64, 0, 312500000, "bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297",
     "p2tr", "5120" + "11" * 32, None, None),
    ("main", "d" * 64, 0, 100000000, "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2", "p2pkh",
     "76a914" + "44" * 20 + "88ac", None, None),
    ("main", "d" * 64, 1, 50000000, "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", "p2wpkh",
     "0014" + "22" * 20, None, None),
    ("main", "d" * 64, 2, 50000000, None, "nulldata", "6a24aa21a9ed" + "55" * 32, None, None),
    ("main", "e" * 64, 0, 40000000, "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", "p2wpkh",
     "0014" + "22" * 20, None, None),
    ("main", "e" * 64, 1, 35000000, "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy", "p2sh",
     "a914" + "33" * 20 + "87", None, None),
    ("testnet4", "f" * 64, 0, 1000000, "tb1q9s3f0w6x7l4ve8kq2dp0ysn5hr8mztc6gj4adq", "p2wpkh",
     "0014" + "66" * 20, "f" * 64, 60000),
    ("signet", "1" * 64, 0, 500000,
     "tb1q4md7eu0y2xkq8aws6r5ndzu3jc9hvp0t6lqf8w", "p2wpkh",
     "0014" + "77" * 20, "1" * 64, 200000),
    ("regtest", "2" * 64, 0, 100000000, "bcrt1q3z0cv2u7le6wg8xnqjf5rm9kdy4hsat2px7wqe", "p2wpkh",
     "0014" + "88" * 20, "2" * 64, 150),
    # the outputs these non-mainnet inputs spend, so balances reconcile
    ("testnet4", "5" * 64, 0, 1000400, "tb1q9s3f0w6x7l4ve8kq2dp0ysn5hr8mztc6gj4adq", "p2wpkh",
     "0014" + "66" * 20, "f" * 64, 60000),
    ("signet", "4" * 64, 0, 500300, "tb1q4md7eu0y2xkq8aws6r5ndzu3jc9hvp0t6lqf8w", "p2wpkh",
     "0014" + "77" * 20, "1" * 64, 200000),
    ("regtest", "3" * 64, 0, 100000000, "bcrt1q3z0cv2u7le6wg8xnqjf5rm9kdy4hsat2px7wqe", "p2wpkh",
     "0014" + "88" * 20, "2" * 64, 150),
]

ADDRESSES = [
    ("main", "bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4", "p2wpkh", 840000, 840001),
    ("main", "bc1p5d7rjq7g6rdk2yhzks9smlaqtedr4dekq08ge8ztwac72sfr9rusxg3297", "p2tr", 840000, 840001),
    ("main", "3J98t1WpEZ73CNmQviecrnyiWrnqRhWNLy", "p2sh", 840000, 840001),
    ("main", "1BvBMSEYstWetqTFn5Au4m4GFg7xJaNVN2", "p2pkh", 840001, 845000),
    ("testnet4", "tb1q9s3f0w6x7l4ve8kq2dp0ysn5hr8mztc6gj4adq", "p2wpkh", 60000, 60000),
    ("signet", "tb1q4md7eu0y2xkq8aws6r5ndzu3jc9hvp0t6lqf8w", "p2wpkh", 200000, 200000),
    ("regtest", "bcrt1q3z0cv2u7le6wg8xnqjf5rm9kdy4hsat2px7wqe", "p2wpkh", 150, 150),
]

SYNC = [("main", "blocks", 845000), ("main", "mempool", 0),
        ("testnet3", "blocks", 0),
        ("testnet4", "blocks", 60000), ("signet", "blocks", 200000),
        ("regtest", "blocks", 150)]

# burn_target.json يُكتب بواسطة burn_address.py من محفظة المالك. المفاتيح لا
# تدخل قاعدة البيانات، فقط العنوان والسكربت ومسار الاشتقاق والأمر.
BURN_JSON = HERE.parent / "burn_target.json"
DESC_JSON = HERE.parent / "burn_descriptor.json"
ZERO_BURN = "1111111111111111111114oLvT2"


def connect(path=DB_PATH):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = DELETE")  # one file on disk, no -wal
    return con


def apply_schema(con):
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    migrate(con)
    return con.execute("PRAGMA user_version").fetchone()[0]


def migrate(con):
    """Bring a ledger.db created by an older make_db.py up to the current schema."""
    have = {r[1] for r in con.execute("PRAGMA table_info(chains)")}
    for col, decl in (("rpc_port", "INTEGER"), ("p2p_port", "INTEGER")):
        if col not in have:
            con.execute(f"ALTER TABLE chains ADD COLUMN {col} {decl}")
            print(f"  migrated: chains.{col} added")
    con.commit()
    if con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='burn_targets'").fetchone():
        have = {r[1] for r in con.execute("PRAGMA table_info(burn_targets)")}
        if "descriptor" not in have:
            con.execute("ALTER TABLE burn_targets ADD COLUMN descriptor TEXT")
            print("  migrated: burn_targets.descriptor added")
    con.commit()


def seed(con):
    con.executemany(
        "INSERT OR REPLACE INTO chains(chain,rpc_port,p2p_port,node_version,"
        "protocol_version,genesis) VALUES (?,?,?,?,?,?)",
        [(c, rpc, p2p, v, proto, GENESIS[c]) for (c, rpc, p2p, v, proto) in CHAINS])
    con.executemany(
        "INSERT OR REPLACE INTO blocks(chain,height,hash,prev_hash,time,bits,n_tx,size_bytes,"
        "weight) VALUES (?,?,?,?,?,?,?,?,?)", SEED_BLOCKS)
    con.executemany(
        "INSERT OR REPLACE INTO txs(chain,txid,block_height,block_time,tx_index,version,"
        "locktime,n_vin,n_vout,total_out_sats,size_bytes,vsize,weight,fee_sats,is_coinbase)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", SEED_TXS)
    con.executemany(
        "INSERT OR REPLACE INTO tx_ins(chain,txid,n,prev_txid,prev_vout,address,script_type,"
        "value_sats,witness_items) VALUES (?,?,?,?,?,?,?,?,?)", SEED_INS)
    con.executemany(
        "INSERT OR REPLACE INTO tx_outs(chain,txid,n,value_sats,address,script_type,"
        "script_pubkey,spent_by_txid,spent_height) VALUES (?,?,?,?,?,?,?,?,?)", SEED_OUTS)
    con.executemany(
        "INSERT OR REPLACE INTO addresses(chain,address,script_type,first_seen_height,"
        "last_seen_height) VALUES (?,?,?,?,?)", ADDRESSES)
    con.executemany(
        "INSERT OR REPLACE INTO sync_state(chain,stream,last_height) VALUES (?,?,?)", SYNC)
    seed_burn(con)
    con.commit()


def seed_burn(con):
    """عنوان الحرق الخاص بالمالك بدل العنوان الصفري، من burn_target.json."""
    import json
    if not BURN_JSON.exists():
        print(f"  {BURN_JSON.name} غير موجود — شغّل python3 burn_address.py أولاً")
        return
    t = json.loads(BURN_JSON.read_text(encoding="utf-8"))
    descs = {}
    if DESC_JSON.exists():
        d = json.loads(DESC_JSON.read_text(encoding="utf-8"))
        for key, v in (d.get("path") or {}).items():
            descs[key] = v.get("watch_only_descriptor")
    rows = [("main", t["address"], t["script_pubkey"], t["derivation_path"],
             t.get("kind", "owner_burn"), t.get("replaces", ZERO_BURN),
             t.get("send_command"), descs.get("main/receive"), t.get("note"))]
    tn = t.get("testnet") or {}
    if tn.get("address"):
        rows.append(("testnet3", tn["address"], tn["script_pubkey"],
                     tn.get("derivation_path"), "owner_burn", ZERO_BURN,
                     t.get("send_command", "").replace(t["address"], tn["address"]),
                     descs.get("testnet3/receive"), t.get("note")))
    # كل عنوان حرق غير نشط ما عدا ما في الملف
    con.execute("UPDATE burn_targets SET active = 0")
    con.executemany(
        "INSERT OR REPLACE INTO burn_targets(chain,address,script_pubkey,derivation_path,"
        "kind,replaces,send_command,descriptor,note,active) VALUES (?,?,?,?,?,?,?,?,?,1)", rows)
    print(f"  burn_targets  {con.execute('SELECT COUNT(*) FROM burn_targets').fetchone()[0]}"
          f" rows (main: {t['address']})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--empty", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--db", default=str(DB_PATH))
    args = ap.parse_args()

    con = connect(args.db)
    print(f"schema applied, user_version={apply_schema(con)}, file={args.db}")
    if not args.empty:
        seed(con)
        for t in ("chains", "blocks", "txs", "tx_ins", "tx_outs", "addresses", "sync_state"):
            n = con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            print(f"  {t:12s} {n:5d} rows")

    if args.check:
        stmts, buf = [], []
        for line in QUERIES.read_text(encoding="utf-8").splitlines():
            if line.lstrip().startswith("--"):
                continue
            buf.append(line)
            if line.rstrip().endswith(";"):
                stmts.append("\n".join(buf).strip())
                buf = []
        ok = bad = 0
        for i, s in enumerate(stmts, 1):
            if not s.strip(" ;"):
                continue
            try:
                con.execute(s).fetchall()
                ok += 1
            except sqlite3.Error as e:
                bad += 1
                print(f"  FAIL #{i}: {e}\n    {s.splitlines()[0]}...")
        print(f"queries: {ok} ok, {bad} failed")
        return 0 if bad == 0 else 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
