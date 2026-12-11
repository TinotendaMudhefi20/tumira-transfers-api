from unittest.mock import patch

import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_reports_unreachable_database(client):
    with patch("transfers.views.connection") as broken:
        broken.cursor.side_effect = OperationalError("connection refused: host=secret-db")
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "error"}  # no exception text leaks out
