"""The database must refuse bad data on its own, whatever the application does."""

from decimal import Decimal

import pytest
from django.conf import settings
from django.db import IntegrityError, connection, transaction

from transfers.models import Customer, Recipient, Transfer
from transfers.money import calculate_fee

from .conftest import QUERIES_SQL, SEED_SQL

# seed.sql / queries.sql are the PostgreSQL versions. The SQLite copies are checked by hand
# with `python manage.py init_local_db` and `python manage.py show_queries`.
postgres_only = pytest.mark.skipif(
    settings.DATABASES["default"]["ENGINE"] != "django.db.backends.postgresql",
    reason="PostgreSQL seed/queries files",
)


def insert_transfer(customer, recipient, **overrides):
    values = {
        "customer": customer,
        "recipient": recipient,
        "amount": Decimal("100.00"),
        "fee": Decimal("3.00"),
        "total": Decimal("103.00"),
        "status": "PENDING",
    }
    values.update(overrides)
    with transaction.atomic():
        return Transfer.objects.create(**values)


def test_valid_row_is_accepted(customer, recipient):
    assert insert_transfer(customer, recipient).id is not None


@pytest.mark.parametrize(
    "overrides",
    [
        {"amount": Decimal("9.99"), "total": Decimal("11.99"), "fee": Decimal("2.00")},
        {"amount": Decimal("1000.01"), "total": Decimal("1030.01"), "fee": Decimal("30.00")},
        {"fee": Decimal("1.99"), "total": Decimal("101.99")},
        {"total": Decimal("100.00")},  # total != amount + fee
        {"status": "REFUNDED"},
        {"status": "pending"},
    ],
    ids=[
        "amount-low",
        "amount-high",
        "fee-below-minimum",
        "total-mismatch",
        "bad-status",
        "lowercase-status",
    ],
)
def test_database_rejects_invalid_transfer(customer, recipient, overrides):
    with pytest.raises(IntegrityError):
        insert_transfer(customer, recipient, **overrides)


def test_database_rejects_recipient_owned_by_another_customer(customer, other_recipient):
    with pytest.raises(IntegrityError):
        insert_transfer(customer, other_recipient)


def test_database_rejects_duplicate_email_ignoring_case(customer):
    with pytest.raises(IntegrityError), transaction.atomic():
        Customer.objects.create(full_name="Someone", email="CUSTOMER@example.com")


def test_database_rejects_blank_names(customer):
    with pytest.raises(IntegrityError), transaction.atomic():
        Recipient.objects.create(customer=customer, full_name="   ")


def test_customer_with_transfers_cannot_be_deleted(customer, recipient):
    insert_transfer(customer, recipient)
    with pytest.raises(IntegrityError), transaction.atomic():
        Customer.objects.filter(pk=customer.id).delete()


@postgres_only
def test_seed_data_is_consistent_with_the_fee_calculator(db):
    with connection.cursor() as cursor:
        cursor.execute(SEED_SQL.read_text())
        cursor.execute("SELECT amount, fee, total, status FROM transfers")
        rows = cursor.fetchall()
        cursor.execute("SELECT count(*) FROM customers")
        customer_count = cursor.fetchone()[0]
        cursor.execute("SELECT count(*) FROM recipients")
        recipient_count = cursor.fetchone()[0]

    assert customer_count >= 3
    assert recipient_count >= 4
    assert len(rows) >= 10
    assert {status for *_, status in rows} == {"PENDING", "PAID", "FAILED", "CANCELLED"}
    for amount, fee, total, _ in rows:
        assert fee == calculate_fee(amount)
        assert total == amount + fee


@postgres_only
def test_queries_sql_runs_against_seed_data(db):
    statements = [s.strip() for s in QUERIES_SQL.read_text().split(";") if s.strip()]
    assert len(statements) == 3

    with connection.cursor() as cursor:
        cursor.execute(SEED_SQL.read_text())

        cursor.execute(statements[0])
        stuck = cursor.fetchall()
        cursor.execute(statements[1])
        monthly = cursor.fetchall()
        cursor.execute(statements[2])
        never_sent = cursor.fetchall()

    assert len(stuck) == 2  # the two PENDING transfers older than an hour
    assert [row[1] for row in never_sent] == ["Chipo Mutasa"]
    totals = [row[3] for row in monthly]
    assert totals == sorted(totals, reverse=True)
    assert monthly[0][1] == "Rudo Chikwanha"
