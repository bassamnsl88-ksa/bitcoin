-- Ledger schema for a Bitcoin Core node (SQLite; Postgres-compatible with minor type edits).
-- Built by db/make_db.py into db/ledger.db. Values are sats in INTEGER (max
-- 2.1e15 fits in 64-bit comfortably), never BTC floats. Chain names match
-- src/chainparamsbase.cpp: main | testnet3 | testnet4 | signet | regtest.

PRAGMA foreign_keys = ON;

-- ---------------------------------------------------------------- bookkeeping
CREATE TABLE IF NOT EXISTS chains (
    chain            TEXT    PRIMARY KEY,     -- main | testnet3 | testnet4 | signet | regtest
    rpc_port         INTEGER,                 -- 8332 | 18332 | 48332 | 38332 | 18443
    p2p_port         INTEGER,                 -- 8333 | 18333 | 48333 | 38333 | 18444
    node_version     TEXT,                    -- "Bitcoin Core v31.3.0"
    protocol_version INTEGER,                 -- 70016+ on current mainnet
    genesis          TEXT,
    added_at         TEXT    NOT NULL DEFAULT (datetime('now'))
);

-- Resume point per chain. Kept next to the node's tip so a re-scan continues
-- from here instead of replaying from genesis.
CREATE TABLE IF NOT EXISTS sync_state (
    chain       TEXT    NOT NULL,
    stream      TEXT    NOT NULL,             -- blocks | mempool | rpc
    last_height INTEGER NOT NULL DEFAULT 0,
    updated_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (chain, stream)
);

-- ---------------------------------------------------------------- blocks
CREATE TABLE IF NOT EXISTS blocks (
    chain      TEXT    NOT NULL,
    height     INTEGER NOT NULL,
    hash       TEXT    NOT NULL,              -- big-endian hex, no 0x
    prev_hash  TEXT    NOT NULL,
    time       INTEGER NOT NULL,              -- header nTime, unix seconds
    bits       TEXT,                          -- compact target, hex
    n_tx       INTEGER NOT NULL DEFAULT 0,
    size_bytes INTEGER,
    weight     INTEGER,
    fetched_at TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (chain, height),
    UNIQUE (chain, hash)
);

CREATE INDEX IF NOT EXISTS idx_blocks_time ON blocks(chain, time);
CREATE INDEX IF NOT EXISTS idx_blocks_prev ON blocks(chain, prev_hash);

-- ---------------------------------------------------------------- transactions
CREATE TABLE IF NOT EXISTS txs (
    chain          TEXT    NOT NULL,
    txid           TEXT    NOT NULL,          -- big-endian hex as bitcoind prints it
    block_height   INTEGER,                   -- NULL = still in mempool
    block_time     INTEGER,
    tx_index       INTEGER,
    version        INTEGER,
    locktime       INTEGER,
    n_vin          INTEGER NOT NULL DEFAULT 0,
    n_vout         INTEGER NOT NULL DEFAULT 0,
    total_out_sats INTEGER,
    size_bytes     INTEGER,
    vsize          INTEGER,
    weight         INTEGER,
    fee_sats       INTEGER,                   -- NULL for coinbase
    is_coinbase    INTEGER NOT NULL DEFAULT 0 CHECK (is_coinbase IN (0,1)),
    PRIMARY KEY (chain, txid)
);

CREATE INDEX IF NOT EXISTS idx_txs_block ON txs(chain, block_height);

-- Inputs. prev_* is NULL for coinbase inputs.
CREATE TABLE IF NOT EXISTS tx_ins (
    chain         TEXT    NOT NULL,
    txid          TEXT    NOT NULL,
    n             INTEGER NOT NULL,
    prev_txid     TEXT,
    prev_vout     INTEGER,
    address       TEXT,                       -- resolved from the spent script
    script_type   TEXT,                       -- p2pkh | p2sh | p2wpkh | p2tr | nulldata
    value_sats    INTEGER,
    witness_items INTEGER,
    PRIMARY KEY (chain, txid, n)
);

CREATE INDEX IF NOT EXISTS idx_ins_prev ON tx_ins(chain, prev_txid, prev_vout);
CREATE INDEX IF NOT EXISTS idx_ins_addr ON tx_ins(chain, address);

-- Outputs. Every spend links back here through (chain, prev_txid, prev_vout).
CREATE TABLE IF NOT EXISTS tx_outs (
    chain         TEXT    NOT NULL,
    txid          TEXT    NOT NULL,
    n             INTEGER NOT NULL,
    value_sats    INTEGER NOT NULL CHECK (value_sats >= 0),
    address       TEXT,                       -- NULL for op_return / non-standard
    script_type   TEXT,
    script_pubkey TEXT,                       -- hex
    spent_by_txid TEXT,                       -- NULL while unspent
    spent_height  INTEGER,
    PRIMARY KEY (chain, txid, n)
);

CREATE INDEX IF NOT EXISTS idx_outs_addr ON tx_outs(chain, address);
CREATE INDEX IF NOT EXISTS idx_outs_utxo ON tx_outs(chain, spent_by_txid);

-- ---------------------------------------------------------------- addresses
CREATE TABLE IF NOT EXISTS burn_targets (
    chain           TEXT    NOT NULL,          -- main | testnet3 | ...
    address         TEXT    NOT NULL,          -- عنوان الحرق المستخدم
    script_pubkey   TEXT    NOT NULL,          -- hex، يستخدمه burn_scan لمطابقة المخارج
    derivation_path TEXT,                      -- m/84'/0'/1237'/0/0
    kind            TEXT    NOT NULL DEFAULT 'owner_burn',
    replaces        TEXT,                      -- العنوان الذي استبدله (مثلاً العنوان الصفري)
    send_command    TEXT,                      -- الأمر الجاهز للإرسال
    descriptor      TEXT,                      -- wpkh(...)#checksum للمراقبة (xpub)
    note            TEXT,
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1)),
    added_at        TEXT    NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (chain, address)
);

CREATE INDEX IF NOT EXISTS idx_burn_active ON burn_targets(chain, active);

CREATE TABLE IF NOT EXISTS addresses (
    chain             TEXT    NOT NULL,
    address           TEXT    NOT NULL,
    script_type       TEXT,
    first_seen_height INTEGER,
    last_seen_height  INTEGER,
    PRIMARY KEY (chain, address)
);

-- ---------------------------------------------------------------- views
-- UTXO set as this database knows it: created, never marked spent.
DROP VIEW IF EXISTS v_utxos;
CREATE VIEW v_utxos AS
SELECT chain, txid, n, value_sats, address, script_type
FROM tx_outs
WHERE spent_by_txid IS NULL AND address IS NOT NULL;

-- Per-address balance in sats: received - sent over confirmed outputs.
DROP VIEW IF EXISTS v_address_balances;
CREATE VIEW v_address_balances AS
SELECT chain,
       address,
       SUM(received)             AS received_sats,
       SUM(sent)                 AS sent_sats,
       SUM(received) - SUM(sent) AS balance_sats
FROM (
    SELECT chain, address, value_sats AS received, 0 AS sent
    FROM tx_outs WHERE address IS NOT NULL
    UNION ALL
    SELECT chain, address, 0 AS received, value_sats AS sent
    FROM tx_ins WHERE address IS NOT NULL AND value_sats IS NOT NULL
)
GROUP BY chain, address;

PRAGMA user_version = 1;
