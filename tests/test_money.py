from decimal import Decimal

import pytest

from transfers.money import (
    CENT,
    FEE_RATE,
    MAX_AMOUNT,
    MIN_AMOUNT,
    MIN_FEE,
    build_quote,
    calculate_fee,
)


@pytest.mark.parametrize(
    ("amount", "expected_fee"),
    [
        ("10.00", "2.00"),
        ("50.00", "2.00"),
        ("66.67", "2.00"),
        ("100.00", "3.00"),
        ("1000.00", "30.00"),
    ],
)
def test_expected_fees_from_the_brief(amount, expected_fee):
    fee = calculate_fee(Decimal(amount))
    assert fee == Decimal(expected_fee)
    assert str(fee) == expected_fee  # always two decimal places


@pytest.mark.parametrize(
    ("amount", "expected_fee"),
    [
        ("66.66", "2.00"),  # 1.9998 -> below the minimum
        ("66.67", "2.00"),  # 2.0001 -> rounds to 2.00
        ("66.84", "2.01"),  # 2.0052 -> first amounts where the 3% beats the minimum
        ("250.00", "7.50"),
        ("75.25", "2.26"),  # 2.2575 -> rounds up
    ],
)
def test_around_the_minimum_fee(amount, expected_fee):
    assert calculate_fee(Decimal(amount)) == Decimal(expected_fee)


@pytest.mark.parametrize(
    ("amount", "expected_fee"),
    [
        ("333.50", "10.01"),  # 10.005 exactly; half-even would give 10.00
        ("133.50", "4.01"),  # 4.005
        ("100.50", "3.02"),  # 3.015
    ],
)
def test_halves_round_up(amount, expected_fee):
    assert calculate_fee(Decimal(amount)) == Decimal(expected_fee)


def test_quote_is_consistent():
    quote = build_quote(Decimal("333.50"))
    assert (quote.amount, quote.fee, quote.total) == (
        Decimal("333.50"),
        Decimal("10.01"),
        Decimal("343.51"),
    )


def test_quote_normalises_to_two_decimal_places():
    quote = build_quote(Decimal("10.5"))
    assert str(quote.amount) == "10.50"
    assert str(quote.total) == "12.50"


@pytest.mark.parametrize(
    ("bad_amount", "error"),
    [
        (10.0, TypeError),  # floats are never accepted
        (10, TypeError),
        ("10.00", TypeError),
        (None, TypeError),
        (True, TypeError),
        (Decimal("0"), ValueError),
        (Decimal("-5.00"), ValueError),
        (Decimal("NaN"), ValueError),
        (Decimal("Infinity"), ValueError),
        (Decimal("10.001"), ValueError),
        (Decimal("1E+40"), ValueError),
    ],
)
def test_invalid_amounts_are_rejected(bad_amount, error):
    with pytest.raises(error):
        calculate_fee(bad_amount)


def test_every_cent_between_the_limits():
    """Property check over all 99,001 valid amounts, from 10.00 to 1000.00."""
    half_cent = Decimal("0.005")
    for cents in range(int(MIN_AMOUNT / CENT), int(MAX_AMOUNT / CENT) + 1):
        amount = Decimal(cents).scaleb(-2)
        quote = build_quote(amount)

        assert quote.fee >= MIN_FEE
        assert quote.fee == quote.fee.quantize(CENT)
        assert quote.total == quote.amount + quote.fee
        # Either the minimum fee applies, or the fee is within half a cent of exactly 3%.
        assert quote.fee == MIN_FEE or abs(quote.fee - amount * FEE_RATE) <= half_cent
