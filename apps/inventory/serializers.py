from decimal import Decimal

from rest_framework import serializers

from welspring.validators import InputSanitizationMixin, StrictValidationMixin

from .models import (
    InventoryBatch,
    InventoryItem,
    InventoryMovement,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)


class SupplierSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for suppliers"""

    class Meta:
        model = Supplier
        fields = "__all__"
        read_only_fields = ["supplier_id", "created_at", "updated_at"]


class SupplierListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing suppliers"""

    class Meta:
        model = Supplier
        fields = [
            "supplier_id",
            "supplier_name",
            "contact_person",
            "phone",
            "is_active",
        ]


class InventoryBatchSerializer(serializers.ModelSerializer):
    """Serializer for inventory batches"""

    item_name = serializers.CharField(source="item.item_name", read_only=True)
    supplier_name = serializers.CharField(
        source="supplier.supplier_name", read_only=True
    )
    is_expired = serializers.SerializerMethodField()
    days_until_expiry = serializers.SerializerMethodField()

    class Meta:
        model = InventoryBatch
        fields = "__all__"
        read_only_fields = ["batch_id", "date_received", "status", "created_at"]

    def get_is_expired(self, obj):
        return obj.is_expired()

    def get_days_until_expiry(self, obj):
        return obj.days_until_expiry()


class InventoryItemSerializer(serializers.ModelSerializer):
    """Detailed serializer for inventory items"""

    preferred_supplier_name = serializers.CharField(
        source="preferred_supplier.supplier_name", read_only=True
    )
    is_low_stock = serializers.SerializerMethodField()
    needs_reorder = serializers.SerializerMethodField()
    stock_value = serializers.SerializerMethodField()
    batches = InventoryBatchSerializer(many=True, read_only=True)

    class Meta:
        model = InventoryItem
        fields = "__all__"
        read_only_fields = ["item_id", "created_at", "updated_at"]

    def get_is_low_stock(self, obj):
        return obj.is_low_stock()

    def get_needs_reorder(self, obj):
        return obj.needs_reorder()

    def get_stock_value(self, obj):
        return str(obj.stock_value())


class InventoryItemListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing inventory items"""

    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = InventoryItem
        fields = [
            "item_id",
            "item_code",
            "item_name",
            "category",
            "unit_of_measure",
            "current_stock",
            "minimum_stock_level",
            "selling_price",
            "is_active",
            "is_low_stock",
        ]

    def get_is_low_stock(self, obj):
        return obj.is_low_stock()


class InventoryMovementSerializer(serializers.ModelSerializer):
    """Serializer for inventory movements"""

    item_name = serializers.CharField(source="item.item_name", read_only=True)
    item_code = serializers.CharField(source="item.item_code", read_only=True)
    performed_by_name = serializers.CharField(
        source="performed_by.full_name", read_only=True
    )
    batch_number = serializers.CharField(source="batch.batch_number", read_only=True)

    class Meta:
        model = InventoryMovement
        fields = "__all__"
        read_only_fields = ["movement_id", "movement_date", "created_at"]


class InventoryMovementListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing movements"""

    item_name = serializers.CharField(source="item.item_name", read_only=True)
    performed_by_name = serializers.CharField(
        source="performed_by.full_name", read_only=True
    )

    class Meta:
        model = InventoryMovement
        fields = [
            "movement_id",
            "item",
            "item_name",
            "movement_type",
            "quantity",
            "movement_date",
            "performed_by_name",
        ]


class PurchaseOrderItemSerializer(serializers.ModelSerializer):
    """Serializer for purchase order items"""

    item_name = serializers.CharField(source="item.item_name", read_only=True)
    item_code = serializers.CharField(source="item.item_code", read_only=True)
    is_fully_received = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrderItem
        fields = "__all__"
        read_only_fields = ["po_item_id", "total_cost", "created_at"]

    def get_is_fully_received(self, obj):
        return obj.is_fully_received()


class PurchaseOrderSerializer(serializers.ModelSerializer):
    """Detailed serializer for purchase orders"""

    supplier_name = serializers.CharField(
        source="supplier.supplier_name", read_only=True
    )
    created_by_name = serializers.CharField(
        source="created_by.full_name", read_only=True
    )
    items = PurchaseOrderItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = PurchaseOrder
        fields = "__all__"
        read_only_fields = [
            "po_id",
            "po_number",
            "order_date",
            "total_amount",
            "created_at",
            "updated_at",
        ]

    def get_item_count(self, obj):
        return obj.items.count()


class PurchaseOrderListSerializer(serializers.ModelSerializer):
    """Lightweight serializer for listing purchase orders"""

    supplier_name = serializers.CharField(
        source="supplier.supplier_name", read_only=True
    )

    class Meta:
        model = PurchaseOrder
        fields = [
            "po_id",
            "po_number",
            "supplier",
            "supplier_name",
            "order_date",
            "expected_delivery_date",
            "total_amount",
            "status",
        ]


class PurchaseOrderCreateSerializer(
    InputSanitizationMixin, StrictValidationMixin, serializers.ModelSerializer
):
    """Serializer for creating purchase orders with items"""

    items = PurchaseOrderItemSerializer(many=True, write_only=True)

    class Meta:
        model = PurchaseOrder
        fields = ["supplier", "expected_delivery_date", "notes", "created_by", "items"]

    def create(self, validated_data):
        items_data = validated_data.pop("items")

        # Create purchase order
        purchase_order = PurchaseOrder.objects.create(**validated_data)

        # Create PO items
        for item_data in items_data:
            PurchaseOrderItem.objects.create(purchase_order=purchase_order, **item_data)

        return purchase_order
