-- SQLite version of db/seed.sql. Fake people only. Run on a fresh database:
-- customers are 1-4, recipients 1-5, transfers 1-12. Timestamps are relative to now,
-- so the queries always have something to show.
--
-- "This month" rows use the earlier of (10 minutes ago, N days into the month), so
-- they are never in the future, even on the 1st.

INSERT INTO customers (id, full_name, email) VALUES
    (1, 'Tendai Moyo',    'tendai.moyo@example.com'),
    (2, 'Rudo Chikwanha', 'rudo.chikwanha@example.com'),
    (3, 'Farai Ndlovu',   'farai.ndlovu@example.com'),
    (4, 'Chipo Mutasa',   'chipo.mutasa@example.com');   -- never sends a transfer

INSERT INTO recipients (id, customer_id, full_name, phone_number) VALUES
    (1, 1, 'Grace Moyo',       '+263770000001'),
    (2, 1, 'Blessing Dube',    '+263770000002'),
    (3, 2, 'Tafara Chikwanha', '+263770000003'),
    (4, 3, 'Memory Sibanda',   '+263770000004'),
    (5, 3, 'Kudzai Ncube',     NULL);

WITH t (id, customer_id, recipient_id, amount, fee, total, status, ts) AS (VALUES
    ( 1, 1, 1,  100.00,  3.00,  103.00, 'PAID',      min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+1 days'))),
    ( 2, 1, 1,  250.00,  7.50,  257.50, 'PAID',      min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+2 days'))),
    ( 3, 1, 2,   66.67,  2.00,   68.67, 'PENDING',   datetime('now', '-3 hours')),
    ( 4, 1, 2,  500.00, 15.00,  515.00, 'CANCELLED', min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+3 days'))),
    ( 5, 2, 3, 1000.00, 30.00, 1030.00, 'PAID',      min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+2 days'))),
    ( 6, 2, 3,   10.00,  2.00,   12.00, 'PENDING',   datetime('now', '-26 hours')),
    ( 7, 2, 3,   50.00,  2.00,   52.00, 'FAILED',    min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+4 days'))),
    ( 8, 3, 4,  333.50, 10.01,  343.51, 'PAID',      min(datetime('now', '-10 minutes'), datetime('now', 'start of month', '+3 days'))),
    ( 9, 3, 5,   75.25,  2.26,   77.51, 'PENDING',   datetime('now', '-10 minutes')),
    (10, 3, 4,  120.00,  3.60,  123.60, 'PAID',      datetime('now', 'start of month', '-5 days')),
    (11, 3, 5,  900.00, 27.00,  927.00, 'PAID',      datetime('now', 'start of month', '-12 days')),
    (12, 1, 1,   45.00,  2.00,   47.00, 'FAILED',    datetime('now', 'start of month', '-8 days'))
)
INSERT INTO transfers (id, customer_id, recipient_id, amount, fee, total, status, created_at, updated_at)
SELECT id, customer_id, recipient_id, amount, fee, total, status, ts, ts FROM t ORDER BY id;
