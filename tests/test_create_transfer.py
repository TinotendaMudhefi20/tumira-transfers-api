import pytest

from transfers.models import Transfer

MISSING = object()


def post_transfer(client, customer_id, recipient_id, amount=MISSING, **extra):
    payload = {"customerId": customer_id, "recipientId": recipient_id, **extra}
    if amount is not MISSING:
        payload["amount"] = amount
    return client.post("/transfers", payload, format="json")


@pytest.mark.parametrize(
    ("amount", "fee", "total"),
    [
        ("10.00", "2.00", "12.00"),  # lower limit
        ("50.00", "2.00", "52.00"),
        ("100.00", "3.00", "103.00"),
        ("333.50", "10.01", "343.51"),
        ("1000.00", "30.00", "1030.00"),  # upper limit
        (66.67, "2.00", "68.67"),  # JSON numbers are accepted too
        (250, "7.50", "257.50"),
    ],
)
def test_creates_pending_transfer(client, customer, recipient, amount, fee, total):
    response = post_transfer(client, customer.id, recipient.id, amount)

    assert response.status_code == 201
    body = response.json()
    assert response["Location"] == f"/transfers/{body['id']}"
    assert body["status"] == "PENDING"
    assert body["customerId"] == customer.id
    assert body["recipientId"] == recipient.id
    assert (body["fee"], body["total"]) == (fee, total)

    saved = Transfer.objects.get(pk=body["id"])
    assert (str(saved.fee), str(saved.total), saved.status) == (fee, total, "PENDING")


@pytest.mark.parametrize(
    ("amount", "field"),
    [
        ("9.99", "amount"),
        ("1000.01", "amount"),
        ("0", "amount"),
        ("-5.00", "amount"),
        ("abc", "amount"),
        ("NaN", "amount"),
        ("10.001", "amount"),
        ("99999999999999999999", "amount"),
        (None, "amount"),
        (True, "amount"),
        (MISSING, "amount"),
    ],
)
def test_rejects_invalid_amount(client, customer, recipient, amount, field):
    response = post_transfer(client, customer.id, recipient.id, amount)

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert field in error["details"]
    assert Transfer.objects.count() == 0


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"amount": "50.00"},
        {"customerId": "x", "recipientId": 1, "amount": "50.00"},
        {"customerId": 1, "recipientId": None, "amount": "50.00"},
        {"customerId": 0, "recipientId": 1, "amount": "50.00"},
        {"customerId": 10**20, "recipientId": 1, "amount": "50.00"},
    ],
)
def test_rejects_invalid_ids_and_missing_fields(client, db, payload):
    response = client.post("/transfers", payload, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"
    assert Transfer.objects.count() == 0


def test_rejects_unknown_customer(client, recipient):
    response = post_transfer(client, 999_999, recipient.id, "50.00")

    assert response.status_code == 400
    assert "customerId" in response.json()["error"]["details"]
    assert Transfer.objects.count() == 0


def test_rejects_unknown_recipient(client, customer):
    response = post_transfer(client, customer.id, 999_999, "50.00")

    assert response.status_code == 400
    assert "recipientId" in response.json()["error"]["details"]
    assert Transfer.objects.count() == 0


def test_rejects_recipient_owned_by_another_customer(client, customer, other_recipient):
    response = post_transfer(client, customer.id, other_recipient.id, "50.00")

    assert response.status_code == 400
    assert Transfer.objects.count() == 0


def test_ownership_error_does_not_reveal_whether_the_recipient_exists(
    client, customer, other_recipient
):
    not_owned = post_transfer(client, customer.id, other_recipient.id, "50.00").json()
    not_found = post_transfer(client, customer.id, 999_999, "50.00").json()

    assert not_owned == not_found


def test_rejects_malformed_json(client, db):
    response = client.post("/transfers", data="{not json", content_type="application/json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "malformed_request"


def test_rejects_json_that_is_not_an_object(client, db):
    response = client.post("/transfers", [1, 2, 3], format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_wrong_method_returns_json_error(client, db):
    response = client.get("/transfers")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
