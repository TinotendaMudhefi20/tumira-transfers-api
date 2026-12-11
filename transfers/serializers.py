"""Request validation and response shape. Business rules live in services.py."""

from rest_framework import serializers

from . import lifecycle
from .models import Customer, Recipient, Transfer
from .money import MAX_AMOUNT, MIN_AMOUNT
from .services import MAX_ID


def _amount_field() -> serializers.DecimalField:
    # More than two decimal places is rejected rather than silently rounded.
    return serializers.DecimalField(
        max_digits=12,
        decimal_places=2,
        min_value=MIN_AMOUNT,
        max_value=MAX_AMOUNT,
        error_messages={
            "invalid": "A valid number is required.",
            "min_value": f"Amount must be at least {MIN_AMOUNT}.",
            "max_value": f"Amount must be at most {MAX_AMOUNT}.",
            "max_decimal_places": "Amount must have at most 2 decimal places.",
            "max_digits": f"Amount must be at most {MAX_AMOUNT}.",
            "max_whole_digits": f"Amount must be at most {MAX_AMOUNT}.",
        },
    )


class CreateTransferSerializer(serializers.Serializer):
    customerId = serializers.IntegerField(min_value=1, max_value=MAX_ID)
    recipientId = serializers.IntegerField(min_value=1, max_value=MAX_ID)
    amount = _amount_field()


class QuoteQuerySerializer(serializers.Serializer):
    amount = _amount_field()


class TransferListQuerySerializer(serializers.Serializer):
    status = serializers.CharField(required=False)

    def validate_status(self, value: str) -> str:
        status = value.strip().upper()
        if status not in lifecycle.ALL_STATUSES:
            allowed = ", ".join(lifecycle.ALL_STATUSES)
            raise serializers.ValidationError(f"Status must be one of: {allowed}.")
        return status


class TransferSerializer(serializers.ModelSerializer):
    customerId = serializers.IntegerField(source="customer_id")
    recipientId = serializers.IntegerField(source="recipient_id")
    createdAt = serializers.DateTimeField(source="created_at")
    updatedAt = serializers.DateTimeField(source="updated_at")

    class Meta:
        model = Transfer
        # Money fields are rendered as strings ("100.00"), never as JSON floats.
        fields = [
            "id",
            "customerId",
            "recipientId",
            "amount",
            "fee",
            "total",
            "status",
            "createdAt",
            "updatedAt",
        ]
        read_only_fields = fields


class CustomerSerializer(serializers.ModelSerializer):
    fullName = serializers.CharField(source="full_name")

    class Meta:
        model = Customer
        fields = ["id", "fullName"]
        read_only_fields = fields


class RecipientSerializer(serializers.ModelSerializer):
    fullName = serializers.CharField(source="full_name")

    class Meta:
        model = Recipient
        fields = ["id", "fullName"]
        read_only_fields = fields
