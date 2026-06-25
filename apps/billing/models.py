import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User
from apps.emr.models import Visit
from apps.patients.models import Patient


class Bill(models.Model):
    """
    Billing header/invoice
    """

    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("partial", "Partially Paid"),
        ("paid", "Fully Paid"),
        ("cancelled", "Cancelled"),
    ]

    bill_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill_number = models.CharField(max_length=50, unique=True, editable=False)
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name="bills")
    visit = models.ForeignKey(
        Visit, on_delete=models.SET_NULL, null=True, blank=True, related_name="bills"
    )
    bill_date = models.DateField(auto_now_add=True)

    # Amounts
    subtotal = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    tax_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    discount_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)
    amount_paid = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )
    amount_outstanding = models.DecimalField(max_digits=10, decimal_places=2)

    # Status and notes
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="pending", db_index=True
    )
    payment_due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    # Metadata
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "bills"
        verbose_name = _("bill")
        verbose_name_plural = _("bills")
        ordering = ["-bill_date"]
        indexes = [
            models.Index(fields=["bill_number"]),
            models.Index(fields=["patient", "bill_date"]),
            models.Index(fields=["status", "bill_date"]),
        ]

    def __str__(self):
        return f"{self.bill_number} - {self.patient.get_full_name()}"

    def save(self, *args, **kwargs):
        # Generate bill number if not set
        if not self.bill_number:
            self.bill_number = self._generate_bill_number()

        # Calculate total
        self.total_amount = self.subtotal + self.tax_amount - self.discount_amount
        self.amount_outstanding = self.total_amount - self.amount_paid

        # Update status based on payment
        if self.amount_paid >= self.total_amount:
            self.status = "paid"
        elif self.amount_paid > 0:
            self.status = "partial"
        elif self.status != "cancelled":
            self.status = "pending"

        super().save(*args, **kwargs)

    def _generate_bill_number(self):
        """Generate unique bill number: INV-YYYYMMDD-XXXX"""
        from django.db.models import Max

        today = timezone.now().date()
        prefix = f"INV-{today.strftime('%Y%m%d')}"

        last_bill = Bill.objects.filter(bill_number__startswith=prefix).aggregate(
            Max("bill_number")
        )

        if last_bill["bill_number__max"]:
            last_number = int(last_bill["bill_number__max"].split("-")[-1])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"{prefix}-{new_number:04d}"

    def record_payment(self, amount):
        """Record a payment against this bill"""
        self.amount_paid += Decimal(str(amount))
        self.save()


class BillItem(models.Model):
    """
    Individual line items in a bill
    """

    SERVICE_TYPE_CHOICES = [
        ("consultation", "Consultation"),
        ("procedure", "Procedure"),
        ("medication", "Medication"),
        ("lab_test", "Laboratory Test"),
        ("imaging", "Imaging/Scan"),
        ("dressing", "Wound Dressing"),
        ("other", "Other"),
    ]

    item_id = models.BigAutoField(primary_key=True)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="items")
    service_type = models.CharField(max_length=20, choices=SERVICE_TYPE_CHOICES)
    description = models.CharField(max_length=255)
    quantity = models.IntegerField(default=1, validators=[MinValueValidator(1)])
    unit_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    total_price = models.DecimalField(max_digits=10, decimal_places=2)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "bill_items"
        verbose_name = _("bill item")
        verbose_name_plural = _("bill items")

    def __str__(self):
        return f"{self.description} - ${self.total_price}"

    def save(self, *args, **kwargs):
        # Calculate total price
        self.total_price = Decimal(str(self.quantity)) * self.unit_price
        super().save(*args, **kwargs)

        # Update bill subtotal
        self.bill.subtotal = sum(item.total_price for item in self.bill.items.all())
        self.bill.save()


class Payment(models.Model):
    """
    Payment transactions
    """

    PAYMENT_METHOD_CHOICES = [
        ("cash", "Cash"),
        ("mobile_money", "Mobile Money"),
        ("card", "Debit/Credit Card"),
        ("bank_transfer", "Bank Transfer"),
        ("medical_aid", "Medical Aid"),
    ]

    MOBILE_MONEY_PROVIDER_CHOICES = [
        ("ecocash", "EcoCash"),
        ("onemoney", "OneMoney"),
        ("innbucks", "Innbucks"),
    ]

    TRANSACTION_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("successful", "Successful"),
        ("failed", "Failed"),
    ]

    payment_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill = models.ForeignKey(Bill, on_delete=models.CASCADE, related_name="payments")
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="payments"
    )
    payment_date = models.DateField(auto_now_add=True)
    payment_time = models.TimeField(auto_now_add=True)
    amount = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )

    # Payment details
    payment_method = models.CharField(max_length=20, choices=PAYMENT_METHOD_CHOICES)
    mobile_money_provider = models.CharField(
        max_length=20, choices=MOBILE_MONEY_PROVIDER_CHOICES, blank=True
    )
    reference_number = models.CharField(
        max_length=255, blank=True, help_text="Paynow ref, transaction ID, etc."
    )
    transaction_status = models.CharField(
        max_length=20, choices=TRANSACTION_STATUS_CHOICES, default="successful"
    )

    # Staff and notes
    received_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "payments"
        verbose_name = _("payment")
        verbose_name_plural = _("payments")
        ordering = ["-payment_date", "-payment_time"]
        indexes = [
            models.Index(fields=["bill", "payment_date"]),
            models.Index(fields=["patient", "payment_date"]),
            models.Index(fields=["payment_method", "payment_date"]),
            models.Index(fields=["reference_number"]),
        ]

    def __str__(self):
        return (
            f"Payment of ${self.amount} - {self.payment_method} - {self.payment_date}"
        )

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)

        # Update bill payment status if successful
        if self.transaction_status == "successful":
            self.bill.record_payment(self.amount)


class MedicalAidClaim(models.Model):
    """
    Medical aid insurance claims tracking
    """

    STATUS_CHOICES = [
        ("submitted", "Submitted"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
        ("paid", "Paid"),
        ("partially_paid", "Partially Paid"),
    ]

    claim_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    bill = models.ForeignKey(
        Bill, on_delete=models.CASCADE, related_name="medical_aid_claims"
    )
    patient = models.ForeignKey(
        Patient, on_delete=models.CASCADE, related_name="medical_aid_claims"
    )
    medical_aid_provider = models.CharField(max_length=100)
    member_number = models.CharField(max_length=50)
    claim_amount = models.DecimalField(max_digits=10, decimal_places=2)
    claim_date = models.DateField(auto_now_add=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="submitted"
    )

    # Approval details
    approval_amount = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True
    )
    rejection_reason = models.TextField(blank=True)
    payment_received_date = models.DateField(null=True, blank=True)
    reference_number = models.CharField(max_length=100, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "medical_aid_claims"
        verbose_name = _("medical aid claim")
        verbose_name_plural = _("medical aid claims")
        ordering = ["-claim_date"]
        indexes = [
            models.Index(fields=["patient", "claim_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Claim {self.reference_number} - {self.patient.get_full_name()}"


class ServicePrice(models.Model):
    """
    Service catalog with pricing
    """

    CATEGORY_CHOICES = [
        ("consultation", "Consultations"),
        ("procedure", "Procedures"),
        ("examination", "Medical Examinations"),
        ("imaging", "Imaging/Scans"),
        ("other", "Other Services"),
    ]

    price_id = models.BigAutoField(primary_key=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    service_name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal("0.01"))]
    )
    is_active = models.BooleanField(default=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "service_prices"
        verbose_name = _("service price")
        verbose_name_plural = _("service prices")
        ordering = ["category", "service_name"]
        indexes = [
            models.Index(fields=["category", "is_active"]),
        ]

    def __str__(self):
        return f"{self.service_name} - ${self.price}"
