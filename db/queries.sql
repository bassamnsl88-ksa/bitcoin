-- Ready-made queries for db/ledger.db (Bitcoin Core).
-- All values are sats (INTEGER); never divide by 1e8 and re-multiply — format
-- only for display, exactly as queries #2 and #3 do.

-- 0) One-time upgrade of an older db/ledger.db that lacks the port columns
--    (port of src/chainparamsbase.cpp). make_db.py does this automatically;
--    kept here so the file documents the migration.
-- ALTER TABLE chains ADD COLUMN rpc_port INTEGER;
-- ALTER TABLE chains ADD COLUMN p2p_port INTEGER;

-- 1) Node footprint per chain
SELECT c.chain, c.rpc_port, c.p2p_port, c.node_version, c.protocol_version,
       (SELECT COUNT(*) FROM blocks b WHERE b.chain = c.chain) AS blocks,
       (SELECT COUNT(*) FROM txs t    WHERE t.chain = c.chain) AS txs,
       (SELECT COUNT(*) FROM tx_outs o WHERE o.chain = c.chain AND o.spent_by_txid IS NULL)
         AS utxos
FROM chains c
ORDER BY c.chain;

-- 2) Per-address balance in BTC, formatted from exact sats
SELECT chain, address,
       printf('%.8f', received_sats / 1e8) AS received_btc,
       printf('%.8f', sent_sats     / 1e8) AS sent_btc,
       printf('%.8f', balance_sats  / 1e8) AS balance_btc,
       balance_sats
FROM v_address_balances
WHERE balance_sats <> 0
ORDER BY balance_sats DESC
LIMIT 50;

-- 3) Fee chain: how much a tx paid, in sats and BTC
SELECT chain, txid, block_height, vsize, fee_sats,
       printf('%.8f', fee_sats / 1e8) AS fee_btc,
       ROUND(1.0 * fee_sats / NULLIF(vsize,0), 2) AS sat_per_vbyte
FROM txs
WHERE fee_sats IS NOT NULL
ORDER BY sat_per_vbyte DESC
LIMIT 25;

-- 4) One transaction with its full input/output detail
SELECT o.n, o.value_sats, printf('%.8f', o.value_sats / 1e8) AS btc,
       o.address, o.script_type, o.spent_by_txid
FROM tx_outs o
WHERE o.chain = 'main'
  AND o.txid = '0000000000000000000000000000000000000000000000000000000000000000'
ORDER BY o.n;

SELECT i.n, i.prev_txid, i.prev_vout, i.address, i.script_type, i.value_sats
FROM tx_ins i
WHERE i.chain = 'main'
  AND i.txid = '0000000000000000000000000000000000000000000000000000000000000000'
ORDER BY i.n;

-- 5) UTXO set as stored, largest first (coin selection dry run)
SELECT chain, txid, n, value_sats, printf('%.8f', value_sats / 1e8) AS btc, address, script_type
FROM v_utxos
WHERE chain = 'main'
ORDER BY value_sats DESC
LIMIT 100;

-- 6) Block cadence: gaps between consecutive blocks, biggest first
SELECT chain, height, time,
       time - (SELECT time FROM blocks p WHERE p.chain = b.chain AND p.height = b.height - 1)
         AS gap_seconds
FROM blocks b
WHERE chain = 'main'
ORDER BY gap_seconds DESC
LIMIT 20;

-- 7) Output types in use (adoption of taproot / segwit / p2sh)
SELECT script_type, COUNT(*) AS outputs,
       SUM(value_sats) AS total_sats,
       printf('%.8f', SUM(value_sats) / 1e8) AS total_btc
FROM tx_outs
WHERE chain = 'main'
GROUP BY script_type
ORDER BY outputs DESC;

-- 8) Coinbase rewards and the fee revenue inside them
SELECT block_height, txid, total_out_sats,
       printf('%.8f', total_out_sats / 1e8) AS coinbase_btc
FROM txs
WHERE chain = 'main' AND is_coinbase = 1
ORDER BY block_height DESC
LIMIT 20;

-- 9) Mempool snapshot rows (block_height IS NULL)
SELECT txid, vsize, fee_sats,
       ROUND(1.0 * fee_sats / NULLIF(vsize,0), 2) AS sat_per_vbyte
FROM txs
WHERE chain = 'main' AND block_height IS NULL
ORDER BY sat_per_vbyte DESC;

-- 10) Address history: revenue and spend over time
SELECT t.block_height, o.txid, o.n,
       printf('%.8f', o.value_sats / 1e8) AS received_btc, o.spent_by_txid
FROM tx_outs o
JOIN txs t ON t.chain = o.chain AND t.txid = o.txid
WHERE o.chain = 'main'
  AND o.address = 'bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4'
ORDER BY t.block_height;

-- 11) Resume points
SELECT * FROM sync_state ORDER BY chain, stream;

-- 13) عنوان الحرق المعتمد (يحل محل العنوان الصفري) والأمر المرتبط به
SELECT chain, address, script_pubkey, derivation_path, kind, replaces,
       send_command, descriptor, active, added_at
FROM burn_targets
WHERE active = 1
ORDER BY chain;

-- 12) Daily block production and total moved
SELECT date(time,'unixepoch') AS day, COUNT(*) AS blocks,
       printf('%.8f', SUM((SELECT SUM(value_sats) FROM tx_outs o
                           WHERE o.chain = b.chain AND o.txid IN
                           (SELECT txid FROM txs t WHERE t.chain = b.chain
                            AND t.block_height = b.height))) / 1e8) AS moved_btc
FROM blocks b
WHERE chain = 'main'
GROUP BY day
ORDER BY day DESC
LIMIT 30;
