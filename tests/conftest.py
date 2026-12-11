"""Shared fixtures.

The test database is built from db/schema.sql, the same file Docker uses, so the
real constraints are exercised and the schema cannot drift from the tests.
"""

from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from django.db import connection
from django.utils import timezone
from rest_framework.test import APIClient

from transfers import lifecycle
from transfers.models import Customer, Recipient, Transfer
from transfers.money import build_quote

DB_DIR = Path(__file__).resolve().parent.parent / "db"
SCHEMA_SQL = DB_DIR / "schema.sql"
SEED_SQL = DB_DIR / "seed.sql"
SQLITE_SCHEMA_SQL = DB_DIR / "sqlite" / "schema.sql"
QUERIES_SQL = DB_DIR / "queries.sql"


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """Extend pytest-django's setup: load the schema file into the fresh test database."""
    with django_db_blocker.unblock():
        if connection.vendor == "sqlite":
            connection.ensure_connection()
            connection.connection.executescript(SQLITE_SCHEMA_SQL.read_text())
        else:
            with connection.cursor() as cursor:
                cursor.execute(SCHEMA_SQL.read_text())


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def customer(db):
    return Customer.objects.create(full_name="Test Customer", email="customer@example.com")


@pytest.fixture
def other_customer(db):
    return Customer.objects.create(full_name="Other Customer", email="other@example.com")


@pytest.fixture
def recipient(customer):
    return Recipient.objects.create(customer=customer, full_name="Test Recipient")


@pytest.fixture
def other_recipient(other_customer):
    return Recipient.objects.create(customer=other_customer, full_name="Other Recipient")


@pytest.fixture
def make_transfer():
    """Insert a transfer directly, bypassing the API, in any status and at any time."""

    def _make(customer, recipient, amount="100.00", status=lifecycle.PENDING, age=None):
        quote = build_quote(Decimal(amount))
        extra = {}
        if age is not None:
            extra = {"created_at": timezone.now() - age, "updated_at": timezone.now() - age}
        return Transfer.objects.create(
            customer=customer,
            recipient=recipient,
            amount=quote.amount,
            fee=quote.fee,
            total=quote.total,
            status=status,
            **extra,
        )

    return _make


@pytest.fixture
def hours():
    return lambda n: timedelta(hours=n)
