"""Thin HTTP layer: parse, call a service, shape the response."""

import logging
from functools import cache
from pathlib import Path

from django.db import Error as DatabaseError
from django.db import connection
from django.http import HttpResponse
from django.views.decorators.http import require_GET
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import (
    CreateTransferSerializer,
    CustomerSerializer,
    QuoteQuerySerializer,
    RecipientSerializer,
    TransferListQuerySerializer,
    TransferSerializer,
)

logger = logging.getLogger(__name__)

UI_FILE = Path(__file__).resolve().parent / "ui" / "index.html"


@cache
def _ui_html() -> str:
    return UI_FILE.read_text(encoding="utf-8")


@require_GET
def home(request):
    """The web interface: one static page that talks to the API below."""
    return HttpResponse(_ui_html(), content_type="text/html; charset=utf-8")


class HealthView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            # Log the fact, not the exception text: it can contain connection details.
            logger.error("health check failed: database unreachable")
            return Response({"status": "error"}, status=503)
        return Response({"status": "ok"})


class TransferCollectionView(APIView):
    def post(self, request):
        serializer = CreateTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        transfer = services.create_transfer(
            customer_id=data["customerId"],
            recipient_id=data["recipientId"],
            amount=data["amount"],
        )
        return Response(
            TransferSerializer(transfer).data,
            status=201,
            headers={"Location": f"/transfers/{transfer.id}"},
        )


class TransferDetailView(APIView):
    def get(self, request, transfer_id: int):
        return Response(TransferSerializer(services.get_transfer(transfer_id)).data)


class TransferCancelView(APIView):
    def patch(self, request, transfer_id: int):
        return Response(TransferSerializer(services.cancel_transfer(transfer_id)).data)


class CustomerTransfersView(APIView):
    def get(self, request, customer_id: int):
        # A plain dict, because DRF silently ignores empty values in a QueryDict.
        # "?status=" should be a validation error, not "no filter".
        raw = {"status": request.query_params["status"]} if "status" in request.query_params else {}
        query = TransferListQuerySerializer(data=raw)
        query.is_valid(raise_exception=True)

        transfers = services.list_customer_transfers(
            customer_id, status=query.validated_data.get("status")
        )
        return Response(TransferSerializer(transfers, many=True).data)


class CustomerListView(APIView):
    def get(self, request):
        return Response(CustomerSerializer(services.list_customers(), many=True).data)


class CustomerRecipientsView(APIView):
    def get(self, request, customer_id: int):
        recipients = services.list_customer_recipients(customer_id)
        return Response(RecipientSerializer(recipients, many=True).data)


class QuoteView(APIView):
    def get(self, request):
        # A plain dict, for the same reason as in CustomerTransfersView.
        raw = {"amount": request.query_params["amount"]} if "amount" in request.query_params else {}
        query = QuoteQuerySerializer(data=raw)
        query.is_valid(raise_exception=True)

        quote = services.get_quote(query.validated_data["amount"])
        return Response(
            {"amount": str(quote.amount), "fee": str(quote.fee), "total": str(quote.total)}
        )
