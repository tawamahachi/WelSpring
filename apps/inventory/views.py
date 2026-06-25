from decimal import Decimal

from django.db import models
from django.db.models import Count, F, Q, Sum
from django.utils import timezone

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import (
    InventoryBatch,
    InventoryItem,
    InventoryMovement,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)
from .serializers import (
    InventoryBatchSerializer,
    InventoryItemListSerializer,
    InventoryItemSerializer,
    InventoryMovementListSerializer,
    InventoryMovementSerializer,
    PurchaseOrderCreateSerializer,
    PurchaseOrderItemSerializer,
    PurchaseOrderListSerializer,
    PurchaseOrderSerializer,
    SupplierListSerializer,
    SupplierSerializer,
)


class SupplierViewSet(viewsets.ModelViewSet):
    """
    API endpoint for suppliers

    list: Get all suppliers
    create: Create new supplier
    retrieve: Get supplier details
    update: Update supplier
    partial_update: Partially update supplier
    destroy: Delete supplier
    active: Get active suppliers only
    """

    queryset = Supplier.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["is_active"]
    search_fields = ["supplier_name", "contact_person", "phone", "email"]
    ordering_fields = ["supplier_name", "created_at"]
    ordering = ["supplier_name"]

    def get_serializer_class(self):
        if self.action == "list":
            return SupplierListSerializer
        return SupplierSerializer

    @action(detail=False, methods=["get"])
    def active(self, request):
        """Get active suppliers only"""
        queryset = self.queryset.filter(is_active=True)
        serializer = SupplierListSerializer(queryset, many=True)
        return Response(serializer.data)


class InventoryItemViewSet(viewsets.ModelViewSet):
    """
    API endpoint for inventory items

    list: Get all inventory items
    create: Create new item
    retrieve: Get item details
    update: Update item
    partial_update: Partially update item
    destroy: Delete item
    low_stock: Get items with low stock
    needs_reorder: Get items needing reorder
    expired_batches: Get items with expired batches
    expiring_soon: Get items expiring in next 30 days
    stock_value: Get total stock value
    """

    queryset = InventoryItem.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = [
        "category",
        "is_active",
        "requires_prescription",
        "preferred_supplier",
    ]
    search_fields = ["item_code", "item_name", "subcategory"]
    ordering_fields = ["item_name", "current_stock", "created_at"]
    ordering = ["item_name"]

    def get_serializer_class(self):
        if self.action == "list":
            return InventoryItemListSerializer
        return InventoryItemSerializer

    @action(detail=False, methods=["get"])
    def low_stock(self, request):
        """Get items with stock below minimum level"""
        queryset = self.queryset.filter(
            current_stock__lte=F("minimum_stock_level"), is_active=True
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = InventoryItemListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = InventoryItemListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def needs_reorder(self, request):
        """Get items at or below reorder point"""
        from django.db.models import F

        queryset = self.queryset.filter(
            current_stock__lte=F("reorder_point"), is_active=True
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = InventoryItemListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = InventoryItemListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def expired_batches(self, request):
        """Get items with expired batches"""
        today = timezone.now().date()
        items_with_expired = InventoryItem.objects.filter(
            batches__expiry_date__lt=today, batches__status="expired"
        ).distinct()

        serializer = InventoryItemListSerializer(items_with_expired, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def expiring_soon(self, request):
        """Get items with batches expiring in next 30 days"""
        from datetime import timedelta

        today = timezone.now().date()
        thirty_days = today + timedelta(days=30)

        items_expiring = InventoryItem.objects.filter(
            batches__expiry_date__range=[today, thirty_days], batches__status="active"
        ).distinct()

        serializer = InventoryItemListSerializer(items_expiring, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stock_value(self, request):
        """Get total stock value"""
        items = self.queryset.filter(is_active=True)

        total_value = Decimal("0.00")
        for item in items:
            total_value += item.stock_value()

        return Response(
            {"total_stock_value": str(total_value), "total_items": items.count()}
        )

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get inventory statistics for dashboard"""
        from datetime import timedelta

        today = timezone.now().date()
        thirty_days = today + timedelta(days=30)

        # Total active items
        total_items = self.queryset.filter(is_active=True).count()

        # Low stock items (current stock <= minimum level)
        low_stock_count = self.queryset.filter(
            current_stock__lte=F("minimum_stock_level"), is_active=True
        ).count()

        # Expiring soon (batches expiring in next 30 days)
        expiring_soon_count = (
            InventoryItem.objects.filter(
                batches__expiry_date__range=[today, thirty_days],
                batches__status="active",
                is_active=True,
            )
            .distinct()
            .count()
        )

        # Total stock value
        items = self.queryset.filter(is_active=True)
        total_value = Decimal("0.00")
        for item in items:
            total_value += item.stock_value()

        return Response(
            {
                "total": total_items,
                "low_stock": low_stock_count,
                "expiring_soon": expiring_soon_count,
                "total_value": f"{total_value:.2f}",
            }
        )


class InventoryBatchViewSet(viewsets.ModelViewSet):
    """
    API endpoint for inventory batches

    list: Get all batches
    create: Create new batch
    retrieve: Get batch details
    update: Update batch
    partial_update: Partially update batch
    destroy: Delete batch
    expired: Get expired batches
    expiring_soon: Get batches expiring soon
    """

    queryset = InventoryBatch.objects.all()
    permission_classes = [IsAuthenticated]
    serializer_class = InventoryBatchSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["item", "status", "supplier"]
    ordering_fields = ["expiry_date", "date_received"]
    ordering = ["expiry_date"]

    @action(detail=False, methods=["get"])
    def expired(self, request):
        """Get expired batches"""
        queryset = self.queryset.filter(status="expired")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def expiring_soon(self, request):
        """Get batches expiring in next 30 days"""
        from datetime import timedelta

        today = timezone.now().date()
        thirty_days = today + timedelta(days=30)

        queryset = self.queryset.filter(
            expiry_date__range=[today, thirty_days], status="active"
        )

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class InventoryMovementViewSet(viewsets.ModelViewSet):
    """
    API endpoint for inventory movements

    list: Get all movements
    create: Record new movement
    retrieve: Get movement details
    update: Update movement (limited)
    destroy: Delete movement
    by_item: Get movements for specific item
    today: Get today's movements
    stock_out_history: Get stock out history
    """

    queryset = InventoryMovement.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["item", "movement_type", "performed_by", "reference_type"]
    ordering_fields = ["movement_date"]
    ordering = ["-movement_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return InventoryMovementListSerializer
        return InventoryMovementSerializer

    @action(detail=False, methods=["get"])
    def by_item(self, request):
        """Get movements for specific item"""
        item_id = request.query_params.get("item_id")
        if not item_id:
            return Response(
                {"error": "item_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(item_id=item_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = InventoryMovementSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = InventoryMovementSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def today(self, request):
        """Get today's movements"""
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_end = timezone.now().replace(
            hour=23, minute=59, second=59, microsecond=999999
        )

        queryset = self.queryset.filter(movement_date__range=[today_start, today_end])

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = InventoryMovementListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = InventoryMovementListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stock_out_history(self, request):
        """Get stock out movements"""
        queryset = self.queryset.filter(
            movement_type__in=["stock_out", "wastage", "expired"]
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = InventoryMovementListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = InventoryMovementListSerializer(queryset, many=True)
        return Response(serializer.data)


class PurchaseOrderViewSet(viewsets.ModelViewSet):
    """
    API endpoint for purchase orders

    list: Get all purchase orders
    create: Create new PO with items
    retrieve: Get PO details
    update: Update PO
    partial_update: Partially update PO
    destroy: Delete PO
    pending: Get pending POs
    receive: Mark PO as received
    cancel: Cancel PO
    """

    queryset = PurchaseOrder.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["supplier", "status", "created_by"]
    search_fields = ["po_number"]
    ordering_fields = ["order_date", "total_amount"]
    ordering = ["-order_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return PurchaseOrderListSerializer
        elif self.action == "create":
            return PurchaseOrderCreateSerializer
        return PurchaseOrderSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get pending/sent/confirmed purchase orders"""
        queryset = self.queryset.filter(status__in=["draft", "sent", "confirmed"])

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PurchaseOrderListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = PurchaseOrderListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        """
        Mark purchase order as received
        Creates inventory movements for all items
        """
        po = self.get_object()

        if po.status == "received":
            return Response(
                {"error": "Purchase order already received"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Update PO status
        po.status = "received"
        po.actual_delivery_date = timezone.now().date()
        po.save()

        # Create inventory movements for each item
        for po_item in po.items.all():
            # Update received quantity
            po_item.quantity_received = po_item.quantity_ordered
            po_item.save()

            # Create stock in movement
            InventoryMovement.objects.create(
                item=po_item.item,
                movement_type="stock_in",
                quantity=po_item.quantity_ordered,
                reference_type="purchase_order",
                reference_id=str(po.po_id),
                notes=f"Received from PO {po.po_number}",
                performed_by=request.user,
            )

        return Response(
            {
                "message": "Purchase order marked as received",
                "purchase_order": PurchaseOrderSerializer(po).data,
            }
        )

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel purchase order"""
        po = self.get_object()

        if po.status == "received":
            return Response(
                {"error": "Cannot cancel received purchase order"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        po.status = "cancelled"
        po.save()

        return Response(
            {
                "message": "Purchase order cancelled",
                "purchase_order": PurchaseOrderSerializer(po).data,
            }
        )
