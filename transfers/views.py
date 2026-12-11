"""Thin HTTP layer: parse, call a service, shape the response."""

import logging

from django.db import Error as DatabaseError
from django.db import connection
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .serializers import (
    CreateTransferSerializer,
    TransferListQuerySerializer,
    TransferSerializer,
)

logger = logging.getLogger(__name__)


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
