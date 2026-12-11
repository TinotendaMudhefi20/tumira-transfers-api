-- The three queries from the brief. Each statement ends with a semicolon.

-- (a) PENDING transfers older than one hour, with customer and recipient names.
--     Oldest first, so the most overdue transfer is at the top.
SELECT t.id          AS transfer_id,
       c.full_name   AS customer_name,
       r.full_name   AS recipient_name,
       t.amount,
       t.fee,
       t.total,
       t.created_at,
       date_trunc('minute', now() - t.created_at) AS age
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < now() - interval '1 hour'
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer for the current month, highest first.
--     Assumption: CANCELLED and FAILED transfers are left out, because no money
--     moved and no fee was earned. To count every transfer, delete the status line.
--     The month boundary uses the database time zone (UTC).
SELECT c.id          AS customer_id,
       c.full_name   AS customer_name,
       COUNT(*)      AS transfer_count,
       SUM(t.amount) AS total_amount,
       SUM(t.fee)    AS total_fees
FROM customers c
JOIN transfers t ON t.customer_id = c.id
WHERE t.created_at >= date_trunc('month', now())
  AND t.created_at <  date_trunc('month', now()) + interval '1 month'
  AND t.status IN ('PENDING', 'PAID')
GROUP BY c.id, c.full_name
ORDER BY total_amount DESC, c.id;

-- (c) Customers who have never sent a transfer.
--     NOT EXISTS is clearer than a LEFT JOIN and has none of the NULL pitfalls of NOT IN.
SELECT c.id AS customer_id, c.full_name, c.email, c.created_at
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers t WHERE t.customer_id = c.id
)
ORDER BY c.id;
