"""Models map onto tables created by db/schema.sql. Django never creates or alters them."""

from django.db import models
from django.db.models.functions import Now


class Customer(models.Model):
    id = models.BigAutoField(primary_key=True)
    full_name = models.TextField()
    email = models.TextField()
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        managed = False
        db_table = "customers"


class Recipient(models.Model):
    id = models.BigAutoField(primary_key=True)
    customer = models.ForeignKey(
        Customer, on_delete=models.DO_NOTHING, db_column="customer_id", related_name="recipients"
    )
    full_name = models.TextField()
    phone_number = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(db_default=Now())

    class Meta:
        managed = False
        db_table = "recipients"


class Transfer(models.Model):
    id = models.BigAutoField(primary_key=True)
    customer = models.ForeignKey(
        Customer, on_delete=models.DO_NOTHING, db_column="customer_id", related_name="transfers"
    )
    recipient = models.ForeignKey(
        Recipient, on_delete=models.DO_NOTHING, db_column="recipient_id", related_name="transfers"
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    fee = models.DecimalField(max_digits=10, decimal_places=2)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.TextField(db_default="PENDING")
    created_at = models.DateTimeField(db_default=Now())
    updated_at = models.DateTimeField(db_default=Now())

    class Meta:
        managed = False
        db_table = "transfers"
