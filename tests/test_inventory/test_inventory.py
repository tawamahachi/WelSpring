"""
Tests for inventory models — stock movements, batch expiry, purchase orders.
"""

from decimal import Decimal

import pytest
from django.utils import timezone
from rest_framework import status

from tests.factories import (InventoryBatchFactory, InventoryItemFactory,
                             SupplierFactory)


@pytest.mark.django_db
class TestInventoryItemModel:
    """Tests for the InventoryItem model."""

    def test_create_item(self):
        item = InventoryItemFactory(item_name="Amoxicillin 500mg")
        assert item.item_id is not None
        assert item.is_active is True

    def test_low_stock(self):
        item = InventoryItemFactory(current_stock=5, minimum_stock_level=10)
        assert item.is_low_stock() is True

    def test_not_low_stock(self):
        item = InventoryItemFactory(current_stock=50, minimum_stock_level=10)
        assert item.is_low_stock() is False

    def test_needs_reorder(self):
        item = InventoryItemFactory(current_stock=15, reorder_point=20)
        assert item.needs_reorder() is True

    def test_stock_value(self):
        item = InventoryItemFactory(current_stock=100, unit_cost=Decimal("5.00"))
        assert item.stock_value() == Decimal("500.00")


@pytest.mark.django_db
class TestInventoryBatchModel:
    """Tests for the InventoryBatch model."""

    def test_not_expired(self):
        batch = InventoryBatchFactory(
            expiry_date=timezone.now().date() + timezone.timedelta(days=100)
        )
        assert batch.is_expired() is False

    def test_expired(self):
        batch = InventoryBatchFactory(
            expiry_date=timezone.now().date() - timezone.timedelta(days=1)
        )
        assert batch.is_expired() is True

    def test_days_until_expiry(self):
        future = timezone.now().date() + timezone.timedelta(days=30)
        batch = InventoryBatchFactory(expiry_date=future)
        assert batch.days_until_expiry() == 30

    def test_auto_status_expired(self):
        batch = InventoryBatchFactory(
            expiry_date=timezone.now().date() - timezone.timedelta(days=1)
        )
        batch.save()
        assert batch.status == "expired"

    def test_auto_status_depleted(self):
        batch = InventoryBatchFactory(
            quantity=0,
            expiry_date=timezone.now().date() + timezone.timedelta(days=100),
        )
        batch.save()
        assert batch.status == "depleted"


@pytest.mark.django_db
class TestInventoryMovement:
    """Tests for stock movement tracking."""

    def test_stock_in_increases_stock(self):
        from apps.inventory.models import InventoryMovement

        item = InventoryItemFactory(current_stock=100)
        batch = InventoryBatchFactory(item=item)
        InventoryMovement.objects.create(
            item=item,
            batch=batch,
            movement_type="stock_in",
            quantity=50,
        )
        item.refresh_from_db()
        assert item.current_stock == 150

    def test_stock_out_decreases_stock(self):
        from apps.inventory.models import InventoryMovement

        item = InventoryItemFactory(current_stock=100)
        InventoryMovement.objects.create(
            item=item,
            movement_type="stock_out",
            quantity=-10,
        )
        item.refresh_from_db()
        assert item.current_stock == 90


@pytest.mark.django_db
class TestPurchaseOrder:
    """Tests for purchase order number generation."""

    def test_auto_po_number(self):
        from apps.inventory.models import PurchaseOrder

        supplier = SupplierFactory()
        po = PurchaseOrder.objects.create(supplier=supplier)
        assert po.po_number.startswith("PO-")

    def test_sequential_po_numbers(self):
        from apps.inventory.models import PurchaseOrder

        supplier = SupplierFactory()
        po1 = PurchaseOrder.objects.create(supplier=supplier)
        po2 = PurchaseOrder.objects.create(supplier=supplier)
        num1 = int(po1.po_number.split("-")[-1])
        num2 = int(po2.po_number.split("-")[-1])
        assert num2 == num1 + 1
