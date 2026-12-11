-- Tumira transfers service: database schema (PostgreSQL 16).
--
-- This file is the single source of truth for the database. Docker, CI and the
-- test suite all load it. Django models are unmanaged and only map to these tables.

CREATE TABLE customers (
    id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    full_name   TEXT        NOT NULL,
    email       TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT customers_full_name_not_blank CHECK (btrim(full_name) <> ''),
    CONSTRAINT customers_email_not_blank     CHECK (btrim(email) <> '')
);

-- Emails are unique regardless of case.
CREATE UNIQUE INDEX customers_email_lower_key ON customers (lower(email));


CREATE TABLE recipients (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT      NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    full_name     TEXT        NOT NULL,
    phone_number  TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT recipients_full_name_not_blank CHECK (btrim(full_name) <> ''),
    -- Lets transfers reference (recipient, owner) together. See transfers below.
    CONSTRAINT recipients_id_customer_id_key UNIQUE (id, customer_id)
);

CREATE INDEX recipients_customer_id_idx ON recipients (customer_id);


CREATE TABLE transfers (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id   BIGINT         NOT NULL REFERENCES customers (id) ON DELETE RESTRICT,
    recipient_id  BIGINT         NOT NULL,
    amount        NUMERIC(10, 2) NOT NULL,
    fee           NUMERIC(10, 2) NOT NULL,
    total         NUMERIC(10, 2) NOT NULL,
    status        TEXT           NOT NULL DEFAULT 'PENDING',
    created_at    TIMESTAMPTZ    NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ    NOT NULL DEFAULT now(),

    CONSTRAINT transfers_status_valid
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    CONSTRAINT transfers_amount_in_range
        CHECK (amount BETWEEN 10.00 AND 1000.00),
    CONSTRAINT transfers_fee_minimum
        CHECK (fee >= 2.00),
    CONSTRAINT transfers_total_is_amount_plus_fee
        CHECK (total = amount + fee),

    -- The recipient must belong to the same customer as the transfer. The database
    -- enforces this even if the application code has a bug.
    CONSTRAINT transfers_recipient_belongs_to_customer
        FOREIGN KEY (recipient_id, customer_id)
        REFERENCES recipients (id, customer_id) ON DELETE RESTRICT
);

-- Customer transfer listing, newest first.
CREATE INDEX transfers_customer_created_idx ON transfers (customer_id, created_at DESC);

-- Small index for "stuck" PENDING transfers (query (a) in queries.sql).
CREATE INDEX transfers_pending_created_idx ON transfers (created_at) WHERE status = 'PENDING';
