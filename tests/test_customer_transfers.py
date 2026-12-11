import pytest


def test_lists_newest_first(client, customer, recipient, make_transfer, hours):
    oldest = make_transfer(customer, recipient, age=hours(5))
    newest = make_transfer(customer, recipient, age=hours(1))
    middle = make_transfer(customer, recipient, age=hours(3))

    response = client.get(f"/customers/{customer.id}/transfers")

    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [newest.id, middle.id, oldest.id]


def test_only_returns_the_customers_own_transfers(
    client, customer, recipient, other_customer, other_recipient, make_transfer
):
    mine = make_transfer(customer, recipient)
    make_transfer(other_customer, other_recipient)

    response = client.get(f"/customers/{customer.id}/transfers")

    assert [t["id"] for t in response.json()] == [mine.id]


@pytest.mark.parametrize("query", ["status=PAID", "status=paid", "status= Paid "])
def test_filters_by_status(client, customer, recipient, make_transfer, query):
    make_transfer(customer, recipient, status="PENDING")
    paid = make_transfer(customer, recipient, status="PAID")

    response = client.get(f"/customers/{customer.id}/transfers?{query}")

    assert response.status_code == 200
    assert [t["id"] for t in response.json()] == [paid.id]


@pytest.mark.parametrize("query", ["status=BOGUS", "status="])
def test_invalid_status_filter_is_400(client, customer, query):
    response = client.get(f"/customers/{customer.id}/transfers?{query}")

    assert response.status_code == 400
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "status" in error["details"]


def test_status_error_lists_the_allowed_values(client, customer):
    response = client.get(f"/customers/{customer.id}/transfers?status=BOGUS")

    message = response.json()["error"]["details"]["status"][0]
    for status in ("PENDING", "PAID", "FAILED", "CANCELLED"):
        assert status in message


def test_customer_with_no_transfers_gets_an_empty_list(client, customer):
    response = client.get(f"/customers/{customer.id}/transfers")

    assert response.status_code == 200
    assert response.json() == []


@pytest.mark.parametrize("customer_id", ["999999", str(10**30)])
def test_unknown_customer_is_404(client, db, customer_id):
    response = client.get(f"/customers/{customer_id}/transfers")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "customer_not_found"
