-- Sample data. Fake people only.
--
-- Run once against an empty schema. Rows are inserted in a fixed order, so on a
-- fresh database customers are 1-4, recipients 1-5 and transfers 1-12. They are
-- linked by email and recipient name, not by hard-coded ids, so the file still
-- works when the identity sequences are further along (the tests rely on that).
-- Timestamps are relative to now(), so the queries in queries.sql always have
-- something to show. Fees are written out by hand and checked against
-- calculate_fee() by tests/test_schema_constraints.py.

-- Helpers that build timestamps relative to the current month. Temporary, so
-- they disappear when the session ends.
CREATE FUNCTION pg_temp.days_into_this_month(n integer) RETURNS timestamptz
LANGUAGE sql AS $$
    SELECT LEAST(now() - interval '10 minutes',
                 date_trunc('month', now()) + make_interval(days => n))
$$;

CREATE FUNCTION pg_temp.days_before_this_month(n integer) RETURNS timestamptz
LANGUAGE sql AS $$
    SELECT date_trunc('month', now()) - make_interval(days => n)
$$;

INSERT INTO customers (full_name, email) VALUES
    ('Tendai Moyo',     'tendai.moyo@example.com'),
    ('Rudo Chikwanha',  'rudo.chikwanha@example.com'),
    ('Farai Ndlovu',    'farai.ndlovu@example.com'),
    ('Chipo Mutasa',    'chipo.mutasa@example.com');   -- never sends a transfer

INSERT INTO recipients (customer_id, full_name, phone_number)
SELECT c.id, v.full_name, v.phone_number
FROM (VALUES
    (1, 'tendai.moyo@example.com',    'Grace Moyo',       '+263770000001'),
    (2, 'tendai.moyo@example.com',    'Blessing Dube',    '+263770000002'),
    (3, 'rudo.chikwanha@example.com', 'Tafara Chikwanha', '+263770000003'),
    (4, 'farai.ndlovu@example.com',   'Memory Sibanda',   '+263770000004'),
    (5, 'farai.ndlovu@example.com',   'Kudzai Ncube',     NULL)
) AS v (seq, email, full_name, phone_number)
JOIN customers c ON c.email = v.email
ORDER BY v.seq;

INSERT INTO transfers
    (customer_id, recipient_id, amount, fee, total, status, created_at, updated_at)
SELECT c.id, r.id, v.amount, v.fee, v.total, v.status, v.ts, v.ts
FROM (VALUES
    -- seq, customer email,               recipient,          amount,  fee,   total,   status,      created_at
    ( 1, 'tendai.moyo@example.com',    'Grace Moyo',        100.00,  3.00,  103.00, 'PAID',      pg_temp.days_into_this_month(1)),
    ( 2, 'tendai.moyo@example.com',    'Grace Moyo',        250.00,  7.50,  257.50, 'PAID',      pg_temp.days_into_this_month(2)),
    ( 3, 'tendai.moyo@example.com',    'Blessing Dube',      66.67,  2.00,   68.67, 'PENDING',   now() - interval '3 hours'),
    ( 4, 'tendai.moyo@example.com',    'Blessing Dube',     500.00, 15.00,  515.00, 'CANCELLED', pg_temp.days_into_this_month(3)),
    ( 5, 'rudo.chikwanha@example.com', 'Tafara Chikwanha', 1000.00, 30.00, 1030.00, 'PAID',      pg_temp.days_into_this_month(2)),
    ( 6, 'rudo.chikwanha@example.com', 'Tafara Chikwanha',   10.00,  2.00,   12.00, 'PENDING',   now() - interval '26 hours'),
    ( 7, 'rudo.chikwanha@example.com', 'Tafara Chikwanha',   50.00,  2.00,   52.00, 'FAILED',    pg_temp.days_into_this_month(4)),
    ( 8, 'farai.ndlovu@example.com',   'Memory Sibanda',    333.50, 10.01,  343.51, 'PAID',      pg_temp.days_into_this_month(3)),
    ( 9, 'farai.ndlovu@example.com',   'Kudzai Ncube',       75.25,  2.26,   77.51, 'PENDING',   now() - interval '10 minutes'),
    (10, 'farai.ndlovu@example.com',   'Memory Sibanda',    120.00,  3.60,  123.60, 'PAID',      pg_temp.days_before_this_month(5)),
    (11, 'farai.ndlovu@example.com',   'Kudzai Ncube',      900.00, 27.00,  927.00, 'PAID',      pg_temp.days_before_this_month(12)),
    (12, 'tendai.moyo@example.com',    'Grace Moyo',         45.00,  2.00,   47.00, 'FAILED',    pg_temp.days_before_this_month(8))
) AS v (seq, email, recipient_name, amount, fee, total, status, ts)
JOIN customers  c ON c.email = v.email
JOIN recipients r ON r.customer_id = c.id AND r.full_name = v.recipient_name
ORDER BY v.seq;
