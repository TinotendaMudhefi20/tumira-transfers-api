import pytest

from transfers.models import Transfer


def test_get_transfer(client, customer, recipient, make_transfer):
    transfer = make_transfer(customer, recipient, "100.00")

    response = client.get(f"/transfers/{transfer.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == transfer.id
    assert (body["amount"], body["fee"], body["total"]) == ("100.00", "3.00", "103.00")
    assert body["status"] == "PENDING"


@pytest.mark.parametrize("path", ["/transfers/999999", "/transfers/abc", "/transfers/-1"])
def test_get_unknown_transfer_is_404(client, db, path):
    response = client.get(path)

    assert response.status_code == 404
    assert "error" in response.json()


def test_get_transfer_with_huge_id_is_404_not_500(client, db):
    response = client.get(f"/transfers/{10**30}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "transfer_not_found"


def test_cancel_pending_transfer(client, customer, recipient, make_transfer):
    transfer = make_transfer(customer, recipient)

    response = client.patch(f"/transfers/{transfer.id}/cancel")

    assert response.status_code == 200
    assert response.json()["status"] == "CANCELLED"
    transfer.refresh_from_db()
    assert transfer.status == "CANCELLED"
    assert transfer.updated_at >= transfer.created_at


def test_cancelling_twice_gives_409(client, customer, recipient, make_transfer):
    transfer = make_transfer(customer, recipient)

    assert client.patch(f"/transfers/{transfer.id}/cancel").status_code == 200
    second = client.patch(f"/transfers/{transfer.id}/cancel")

    assert second.status_code == 409
    assert second.json()["error"]["code"] == "invalid_transfer_state"
    assert "CANCELLED" in second.json()["error"]["message"]


@pytest.mark.parametrize("status", ["PAID", "FAILED", "CANCELLED"])
def test_cannot_cancel_a_transfer_that_is_not_pending(
    client, customer, recipient, make_transfer, status
):
    transfer = make_transfer(customer, recipient, status=status)

    response = client.patch(f"/transfers/{transfer.id}/cancel")

    assert response.status_code == 409
    assert Transfer.objects.get(pk=transfer.id).status == status  # unchanged


def test_cancel_unknown_transfer_is_404(client, db):
    response = client.patch("/transfers/999999/cancel")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "transfer_not_found"


def test_cancel_with_huge_id_is_404_not_500(client, db):
    assert client.patch(f"/transfers/{10**30}/cancel").status_code == 404


def test_cancel_only_accepts_patch(client, customer, recipient, make_transfer):
    transfer = make_transfer(customer, recipient)

    assert client.post(f"/transfers/{transfer.id}/cancel").status_code == 405
    assert Transfer.objects.get(pk=transfer.id).status == "PENDING"
