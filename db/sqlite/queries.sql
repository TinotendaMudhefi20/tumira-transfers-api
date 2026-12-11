-- SQLite version of db/queries.sql. Each statement ends with a semicolon.

-- (a) PENDING transfers older than one hour, with customer and recipient names
SELECT t.id          AS transfer_id,
       c.full_name   AS customer_name,
       r.full_name   AS recipient_name,
       printf('%.2f', t.amount) AS amount,
       printf('%.2f', t.fee)    AS fee,
       printf('%.2f', t.total)  AS total,
       t.created_at,
       round((julianday('now') - julianday(t.created_at)) * 24, 1) AS age_hours
FROM transfers t
JOIN customers  c ON c.id = t.customer_id
JOIN recipients r ON r.id = t.recipient_id
WHERE t.status = 'PENDING'
  AND t.created_at < datetime('now', '-1 hour')
ORDER BY t.created_at;

-- (b) Total amount and total fees per customer this month, highest first
--     CANCELLED and FAILED transfers are left out (no money moved, no fee earned).
SELECT c.id                       AS customer_id,
       c.full_name                AS customer_name,
       COUNT(*)                   AS transfer_count,
       printf('%.2f', SUM(t.amount)) AS total_amount,
       printf('%.2f', SUM(t.fee))    AS total_fees
FROM customers c
JOIN transfers t ON t.customer_id = c.id
WHERE t.created_at >= datetime('now', 'start of month')
  AND t.created_at <  datetime('now', 'start of month', '+1 month')
  AND t.status IN ('PENDING', 'PAID')
GROUP BY c.id, c.full_name
ORDER BY SUM(t.amount) DESC, c.id;

-- (c) Customers who have never sent a transfer
SELECT c.id AS customer_id, c.full_name, c.email, c.created_at
FROM customers c
WHERE NOT EXISTS (
    SELECT 1 FROM transfers t WHERE t.customer_id = c.id
)
ORDER BY c.id;
