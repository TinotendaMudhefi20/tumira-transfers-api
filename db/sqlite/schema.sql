-- SQLite version of db/schema.sql, for running the API locally without PostgreSQL.
-- PostgreSQL (db/schema.sql) stays the real target; keep the two files in step.
--
-- Differences: SQLite has no exact NUMERIC type, so money columns are DECIMAL (stored as
-- numbers) and the "total = amount + fee" check allows half a cent of float noise.
-- The application always computes money with Python Decimal; only storage differs.

CREATE TABLE customers (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name   TEXT     NOT NULL,
    email       TEXT     NOT NULL,
    created_at  DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),
    CONSTRAINT customers_full_name_not_blank CHECK (trim(full_name) <> ''),
    CONSTRAINT customers_email_not_blank     CHECK (trim(email) <> '')
);

CREATE UNIQUE INDEX customers_email_lower_key ON customers (lower(email));


CREATE TABLE recipients (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id   INTEGER  NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    full_name     TEXT     NOT NULL,
    phone_number  TEXT,
    created_at    DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),
    CONSTRAINT recipients_full_name_not_blank CHECK (trim(full_name) <> ''),
    CONSTRAINT recipients_id_customer_id_key UNIQUE (id, customer_id)
);

CREATE INDEX recipients_customer_id_idx ON recipients (customer_id);


CREATE TABLE transfers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_id   INTEGER NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    recipient_id  INTEGER NOT NULL,
    amount        DECIMAL(10, 2) NOT NULL,
    fee           DECIMAL(10, 2) NOT NULL,
    total         DECIMAL(10, 2) NOT NULL,
    status        TEXT     NOT NULL DEFAULT 'PENDING',
    created_at    DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),
    updated_at    DATETIME NOT NULL DEFAULT (strftime('%Y-%m-%d %H:%M:%f', 'now')),

    CONSTRAINT transfers_status_valid
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    CONSTRAINT transfers_amount_in_range
        CHECK (amount BETWEEN 10.00 AND 1000.00),
    CONSTRAINT transfers_fee_minimum
        CHECK (fee >= 2.00),
    CONSTRAINT transfers_total_is_amount_plus_fee
        CHECK (abs(total - (amount + fee)) < 0.005),

    -- The recipient must belong to the same customer as the transfer.
    CONSTRAINT transfers_recipient_belongs_to_customer
        FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id) ON DELETE RESTRICT
);

CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
