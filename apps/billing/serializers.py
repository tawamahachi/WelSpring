from decimal import Decimal

from rest_framework import serializers

from welspring.validators import InputSanitizationMixin, StrictValidationMixin

from .models import Bill, BillItem, MedicalAidClaim, Payment, ServicePrice


class BillItemSerializer(serializers.ModelSerializer):
    """Serializer for bill items"""

    class Meta:
        model = BillItem
        fields = "__all__"
        read_only_fields = ["item_id", "total_price", "created_at"]


class BillItemCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating bill items (without bill reference)"""

    class Meta:
        model = BillItem
        fields = ["service_type", "description", "quantity", "unit_price"]


class BillSerializer(serializers.ModelSerializer):
    """Detailed serializer for Bill with items"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True
    )
    items = BillItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()
    is_overdue = serializers.SerializerMethodField()
    payment_count = serializers.SerializerMethodField()

    class Meta:
        model = Bill
        fields = "__all__"
        read_only_fields = [
            "bill_id",
            "bill_number",
            "bill_date",
            "total_amount",
            "amount_outstanding",
            "status",
            "created_at",
            "updated_at",
        ]

    def get_item_count(self, obj):
        return obj.items.count()

    def get_is_overdue(self, obj):
        from django.utils import timezone

        if obj.payment_due_date and obj.status not in ["paid", "cancelled"]:
            return timezone.now().date() > obj.payment_due_date
        return False

    def get_payment_count(self, obj):
        return obj.payments.filter(transaction_status="successful").count()


class BillListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing bills"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )

    class Meta:
        model = Bill
        fields = [
            "bill_id",
            "bill_number",
            "patient",
            "patient_name",
            "patient_number",
            "bill_date",
            "total_amount",
            "amount_paid",
            "amount_outstanding",
            "status",
            "payment_due_date",
        ]


class BillCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating bills with items"""

    items = BillItemCreateSerializer(many=True, write_only=True)

    class Meta:
        model = Bill
        fields = [
            "patient",
            "visit",
            "items",
            "tax_amount",
            "discount_amount",
            "payment_due_date",
            "notes",
            "created_by",
        ]

    def create(self, validated_data):
        items_data = validated_data.pop("items")

        # Calculate subtotal from items
        subtotal = Decimal("0.00")
        for item_data in items_data:
            quantity = Decimal(str(item_data["quantity"]))
            unit_price = item_data["unit_price"]
            subtotal += quantity * unit_price

        # Create bill
        bill = Bill.objects.create(subtotal=subtotal, **validated_data)

        # Create bill items
        for item_data in items_data:
            BillItem.objects.create(bill=bill, **item_data)

        return bill


class PaymentSerializer(serializers.ModelSerializer):
    """Serializer for payments"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)
    received_by_name = serializers.CharField(
        source="received_by.full_name", read_only=True
    )

    class Meta:
        model = Payment
        fields = "__all__"
        read_only_fields = ["payment_id", "payment_date", "payment_time", "created_at"]


class PaymentListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing payments"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)

    class Meta:
        model = Payment
        fields = [
            "payment_id",
            "bill",
            "bill_number",
            "patient",
            "patient_name",
            "payment_date",
            "amount",
            "payment_method",
            "transaction_status",
        ]


class PaymentCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating payments"""

    class Meta:
        model = Payment
        fields = [
            "bill",
            "patient",
            "amount",
            "payment_method",
            "mobile_money_provider",
            "reference_number",
            "transaction_status",
            "received_by",
            "notes",
        ]

    def validate(self, data):
        """Validate payment amount doesn't exceed outstanding amount"""
        bill = data.get("bill")
        amount = data.get("amount")

        if amount > bill.amount_outstanding:
            raise serializers.ValidationError(
                f"Payment amount (${amount}) exceeds outstanding amount (${bill.amount_outstanding})"
            )

        return data


class MedicalAidClaimSerializer(serializers.ModelSerializer):
    """Serializer for medical aid claims"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    patient_number = serializers.CharField(
        source="patient.patient_number", read_only=True
    )
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)

    class Meta:
        model = MedicalAidClaim
        fields = "__all__"
        read_only_fields = ["claim_id", "claim_date", "created_at", "updated_at"]


class MedicalAidClaimListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing claims"""

    patient_name = serializers.CharField(source="patient.get_full_name", read_only=True)
    bill_number = serializers.CharField(source="bill.bill_number", read_only=True)

    class Meta:
        model = MedicalAidClaim
        fields = [
            "claim_id",
            "bill",
            "bill_number",
            "patient",
            "patient_name",
            "medical_aid_provider",
            "claim_amount",
            "claim_date",
            "status",
            "reference_number",
        ]


class ServicePriceSerializer(serializers.ModelSerializer):
    """Serializer for service prices"""

    class Meta:
        model = ServicePrice
        fields = "__all__"
        read_only_fields = ["price_id", "created_at", "updated_at"]


class ServicePriceListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing service prices"""

    class Meta:
        model = ServicePrice
        fields = ["price_id", "category", "service_name", "price", "is_active"]
