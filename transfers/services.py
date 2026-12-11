"""Transfer business operations. Views call these; they know nothing about HTTP."""

import logging
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models.functions import Now

from . import lifecycle
from .errors import (
    CustomerNotFound,
    InvalidTransferRequest,
    InvalidTransferState,
    TransferNotFound,
)
from .models import Customer, Recipient, Transfer
from .money import Quote, build_quote

logger = logging.getLogger(__name__)

# Largest value of a BIGINT column. Anything above it cannot exist, and sending it
# to PostgreSQL would raise an error instead of simply matching no rows.
MAX_ID = 2**63 - 1


def create_transfer(*, customer_id: int, recipient_id: int, amount: Decimal) -> Transfer:
    """Create a PENDING transfer for one of the customer's saved recipients.

    Raises InvalidTransferRequest if the customer is unknown or the recipient is
    not one of that customer's recipients. The database enforces the same
    ownership rule with a composite foreign key, as a backstop.
    """
    quote = build_quote(amount)
    try:
        with transaction.atomic():
            if not Customer.objects.filter(pk=customer_id).exists():
                raise InvalidTransferRequest(
                    "Invalid input.", {"customerId": ["Customer not found."]}
                )
            # One message for "does not exist" and "belongs to someone else", so the
            # API does not reveal which recipient ids exist for other customers.
            if not Recipient.objects.filter(pk=recipient_id, customer_id=customer_id).exists():
                raise InvalidTransferRequest(
                    "Invalid input.",
                    {"recipientId": ["Recipient not found for this customer."]},
                )
            transfer = Transfer.objects.create(
                customer_id=customer_id,
                recipient_id=recipient_id,
                amount=quote.amount,
                fee=quote.fee,
                total=quote.total,
                status=lifecycle.PENDING,
            )
    except IntegrityError:
        # Only reachable through a race (e.g. the recipient vanished after the check).
        logger.warning("transfer insert rejected by database constraint")
        raise InvalidTransferRequest("Transfer could not be saved.") from None

    logger.info("transfer created id=%s customer_id=%s", transfer.id, customer_id)
    return transfer


def get_transfer(transfer_id: int) -> Transfer:
    transfer = None
    if transfer_id <= MAX_ID:
        transfer = Transfer.objects.filter(pk=transfer_id).first()
    if transfer is None:
        raise TransferNotFound(f"Transfer {transfer_id} not found.")
    return transfer


def cancel_transfer(transfer_id: int) -> Transfer:
    """Cancel a PENDING transfer.

    The status check and the change happen in one UPDATE ... WHERE statement, so
    two simultaneous cancels cannot both succeed and no explicit lock is needed.
    """
    if transfer_id > MAX_ID:
        raise TransferNotFound(f"Transfer {transfer_id} not found.")

    cancellable_from = lifecycle.sources_for(lifecycle.CANCELLED)
    with transaction.atomic():
        changed = Transfer.objects.filter(pk=transfer_id, status__in=cancellable_from).update(
            status=lifecycle.CANCELLED, updated_at=Now()
        )

        if changed == 0:
            current = (
                Transfer.objects.filter(pk=transfer_id).values_list("status", flat=True).first()
            )
            if current is None:
                raise TransferNotFound(f"Transfer {transfer_id} not found.")
            raise InvalidTransferState(
                f"Transfer {transfer_id} is {current} and cannot be cancelled. "
                f"Only {lifecycle.PENDING} transfers can be cancelled."
            )
        transfer = Transfer.objects.get(pk=transfer_id)

    logger.info("transfer cancelled id=%s", transfer_id)
    return transfer


def list_customer_transfers(customer_id: int, status: str | None = None) -> list[Transfer]:
    """A customer's transfers, newest first, optionally filtered by status."""
    if customer_id > MAX_ID or not Customer.objects.filter(pk=customer_id).exists():
        raise CustomerNotFound(f"Customer {customer_id} not found.")

    transfers = Transfer.objects.filter(customer_id=customer_id)
    if status is not None:
        transfers = transfers.filter(status=status)
    return list(transfers.order_by("-created_at", "-id"))


def get_quote(amount: Decimal) -> Quote:
    """The fee and total for an amount, so screens can show them before sending."""
    return build_quote(amount)


def list_customers() -> list[Customer]:
    return list(Customer.objects.order_by("id"))


def list_customer_recipients(customer_id: int) -> list[Recipient]:
    if customer_id > MAX_ID or not Customer.objects.filter(pk=customer_id).exists():
        raise CustomerNotFound(f"Customer {customer_id} not found.")
    return list(Recipient.objects.filter(customer_id=customer_id).order_by("full_name", "id"))
