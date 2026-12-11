"""Money rules: limits, fee calculation and quotes.

Pure Python. Nothing here touches Django or the database, so it is easy to test
and easy to reason about.

Rounding: fees are rounded to the cent with ROUND_HALF_UP. Python's default for
Decimal is ROUND_HALF_EVEN (banker's rounding), which turns a fee of 10.005 into
10.00. Half-up turns it into 10.01, which is what a customer expects to see on a
receipt, and it matches what PostgreSQL's round() does for positive numbers.
Amounts have at most two decimal places, so amount * 3% has at most four and the
multiplication itself is exact.
"""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")
FEE_RATE = Decimal("0.03")
MIN_FEE = Decimal("2.00")
MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")


@dataclass(frozen=True)
class Quote:
    """What a customer pays for one transfer."""

    amount: Decimal
    fee: Decimal
    total: Decimal


def _check_amount(amount: object) -> Decimal:
    """Return ``amount`` if it is a usable monetary value, otherwise raise.

    Floats are rejected on purpose: 0.1 + 0.2 is not 0.3, and money must never
    pass through binary floating point.
    """
    if isinstance(amount, bool) or not isinstance(amount, Decimal):
        raise TypeError(f"amount must be a Decimal, got {type(amount).__name__}")
    if not amount.is_finite():
        raise ValueError("amount must be a finite number")
    if amount <= 0:
        raise ValueError("amount must be greater than zero")
    try:
        has_sub_cent_part = amount != amount.quantize(CENT)
    except InvalidOperation:
        raise ValueError("amount is too large") from None
    if has_sub_cent_part:
        raise ValueError("amount must have at most 2 decimal places")
    return amount


def calculate_fee(amount: Decimal) -> Decimal:
    """Return the fee for ``amount``: 3%, rounded half-up to the cent, minimum 2.00.

    This does not check the 10.00-1000.00 transfer limits. That is a rule about
    transfers, and it is enforced where transfers are validated.
    """
    amount = _check_amount(amount)
    percentage_fee = (amount * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(percentage_fee, MIN_FEE)


def build_quote(amount: Decimal) -> Quote:
    """Return amount, fee and total, all at two decimal places and consistent."""
    amount = _check_amount(amount).quantize(CENT)
    fee = calculate_fee(amount)
    return Quote(amount=amount, fee=fee, total=amount + fee)
