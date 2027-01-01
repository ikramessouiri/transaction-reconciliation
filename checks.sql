-- Count each side before joining so duplicates cannot multiply matches.
WITH source_counts AS (
    SELECT transaction_id, COUNT(*) AS n FROM source GROUP BY transaction_id
),
target_counts AS (
    SELECT transaction_id, COUNT(*) AS n FROM target GROUP BY transaction_id
),
matched AS (
    SELECT s.transaction_id, s.date AS old_date, t.date AS new_date,
           s.amount_minor_units AS old_amount, t.amount_minor_units AS new_amount,
           s.currency AS old_currency, t.currency AS new_currency
    FROM source s
    JOIN target t USING (transaction_id)
    JOIN source_counts a USING (transaction_id)
    JOIN target_counts b USING (transaction_id)
    WHERE a.n = 1 AND b.n = 1
)
SELECT a.transaction_id, 'missing' AS issue
FROM source_counts a LEFT JOIN target_counts b USING (transaction_id)
WHERE b.n IS NULL
UNION ALL
SELECT b.transaction_id, 'unexpected'
FROM target_counts b LEFT JOIN source_counts a USING (transaction_id)
WHERE a.n IS NULL
UNION ALL
SELECT transaction_id, 'duplicate_source' FROM source_counts WHERE n > 1
UNION ALL
SELECT transaction_id, 'duplicate_target' FROM target_counts WHERE n > 1
UNION ALL
SELECT transaction_id, 'amount_minor_units' FROM matched WHERE old_amount <> new_amount
UNION ALL
SELECT transaction_id, 'date' FROM matched WHERE old_date <> new_date
UNION ALL
SELECT transaction_id, 'currency' FROM matched WHERE old_currency <> new_currency
ORDER BY 1, 2;
