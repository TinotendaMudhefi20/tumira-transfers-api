"""Endpoints and the page that the web interface uses."""

import pytest


def test_home_page_is_served(client, db):
    response = client.get("/")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/html")
    assert "Tumira" in response.content.decode()


def test_home_page_rejects_other_methods(client, db):
    assert client.post("/", {}, format="json").status_code == 405


def test_lists_customers(client, customer, other_customer):
    response = client.get("/customers")

    assert response.status_code == 200
    assert response.json() == [
        {"id": customer.id, "fullName": "Test Customer"},
        {"id": other_customer.id, "fullName": "Other Customer"},
    ]  # ids and names only, no emails


def test_lists_only_the_customers_own_recipients(client, customer, recipient, other_recipient):
    response = client.get(f"/customers/{customer.id}/recipients")

    assert response.status_code == 200
    assert response.json() == [{"id": recipient.id, "fullName": "Test Recipient"}]


@pytest.mark.parametrize("customer_id", ["999999", str(10**30)])
def test_recipients_of_unknown_customer_is_404(client, db, customer_id):
    response = client.get(f"/customers/{customer_id}/recipients")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "customer_not_found"


@pytest.mark.parametrize(
    ("amount", "fee", "total"),
    [
        ("10", "2.00", "12.00"),
        ("66.67", "2.00", "68.67"),
        ("100.00", "3.00", "103.00"),
        ("333.50", "10.01", "343.51"),
        ("1000", "30.00", "1030.00"),
    ],
)
def test_quote_matches_what_a_transfer_would_cost(client, db, amount, fee, total):
    response = client.get(f"/quote?amount={amount}")

    assert response.status_code == 200
    body = response.json()
    assert (body["fee"], body["total"]) == (fee, total)
    assert body["amount"] == f"{float(amount):.2f}"


@pytest.mark.parametrize(
    "query",
    [
        "",
        "?amount=",
        "?amount=5",
        "?amount=1000.01",
        "?amount=10.001",
        "?amount=abc",
        "?amount=-20",
    ],
)
def test_quote_rejects_invalid_amounts(client, db, query):
    response = client.get(f"/quote{query}")

    assert response.status_code == 400
    assert "amount" in response.json()["error"]["details"]
