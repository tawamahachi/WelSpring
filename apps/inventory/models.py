import uuid
from decimal import Decimal

from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import User


class Supplier(models.Model):
    """
    Supplier/vendor information
    """

    supplier_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    supplier_name = models.CharField(max_length=200)
    contact_person = models.CharField(max_length=200, blank=True)
    phone = models.CharField(max_length=20)
    email = models.EmailField(blank=True)
    physical_address = models.TextField(blank=True)
    payment_terms = models.CharField(
        max_length=200, blank=True, help_text="e.g., 30 days, COD"
    )
    is_active = models.BooleanField(default=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "suppliers"
        verbose_name = _("supplier")
        verbose_name_plural = _("suppliers")
        ordering = ["supplier_name"]

    def __str__(self):
        return self.supplier_name


class InventoryItem(models.Model):
    """
    Inventory items (medications, supplies, equipment)
    """

    CATEGORY_CHOICES = [
        ("medication", "Medication"),
        ("supply", "Medical Supply"),
        ("equipment", "Equipment"),
    ]

    UNIT_CHOICES = [
        ("tablets", "Tablets"),
        ("capsules", "Capsules"),
        ("bottles", "Bottles"),
        ("vials", "Vials"),
        ("syringes", "Syringes"),
        ("boxes", "Boxes"),
        ("pieces", "Pieces"),
        ("packs", "Packs"),
        ("rolls", "Rolls"),
        ("liters", "Liters"),
        ("ml", "Milliliters"),
        ("grams", "Grams"),
        ("kg", "Kilograms"),
    ]

    item_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item_code = models.CharField(max_length=50, unique=True)
    item_name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    subcategory = models.CharField(
        max_length=100,
        blank=True,
        help_text="e.g., antibiotics, analgesics, dressings, syringes",
    )
    unit_of_measure = models.CharField(max_length=20, choices=UNIT_CHOICES)

    # Stock levels
    current_stock = models.IntegerField(default=0)
    minimum_stock_level = models.IntegerField(
        default=10, help_text="Reorder alert threshold"
    )
    reorder_point = models.IntegerField(default=20)
    reorder_quantity = models.IntegerField(
        default=100, help_text="Default reorder quantity"
    )

    # Pricing
    unit_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    selling_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    # Supplier
    preferred_supplier = models.ForeignKey(
        Supplier, on_delete=models.SET_NULL, null=True, blank=True, related_name="items"
    )

    # Medication specific
    requires_prescription = models.BooleanField(
        default=False, help_text="For medications only"
    )

    # Status
    is_active = models.BooleanField(default=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inventory_items"
        verbose_name = _("inventory item")
        verbose_name_plural = _("inventory items")
        ordering = ["item_name"]
        indexes = [
            models.Index(fields=["item_code"]),
            models.Index(fields=["category", "is_active"]),
            models.Index(fields=["current_stock"]),
        ]

    def __str__(self):
        return f"{self.item_code} - {self.item_name}"

    def is_low_stock(self):
        """Check if stock is below minimum level"""
        return self.current_stock <= self.minimum_stock_level

    def needs_reorder(self):
        """Check if stock is at or below reorder point"""
        return self.current_stock <= self.reorder_point

    def stock_value(self):
        """Calculate total value of current stock"""
        return self.current_stock * self.unit_cost


class InventoryBatch(models.Model):
    """
    Track inventory batches with expiry dates (important for medications)
    """

    STATUS_CHOICES = [
        ("active", "Active"),
        ("expired", "Expired"),
        ("depleted", "Depleted"),
    ]

    batch_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item = models.ForeignKey(
        InventoryItem, on_delete=models.CASCADE, related_name="batches"
    )
    batch_number = models.CharField(max_length=100)
    quantity = models.IntegerField(validators=[MinValueValidator(0)])
    expiry_date = models.DateField()
    date_received = models.DateField(auto_now_add=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="active")

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventory_batches"
        verbose_name = _("inventory batch")
        verbose_name_plural = _("inventory batches")
        ordering = ["expiry_date"]
        indexes = [
            models.Index(fields=["item", "expiry_date"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self):
        return f"Batch {self.batch_number} - {self.item.item_name}"

    def is_expired(self):
        """Check if batch has expired"""
        return timezone.now().date() > self.expiry_date

    def days_until_expiry(self):
        """Calculate days until expiry"""
        delta = self.expiry_date - timezone.now().date()
        return delta.days

    def save(self, *args, **kwargs):
        # Auto-update status based on expiry and quantity
        if self.is_expired():
            self.status = "expired"
        elif self.quantity <= 0:
            self.status = "depleted"
        else:
            self.status = "active"
        super().save(*args, **kwargs)


class InventoryMovement(models.Model):
    """
    Track all inventory movements (stock in, stock out, adjustments)
    """

    MOVEMENT_TYPE_CHOICES = [
        ("stock_in", "Stock In (Purchase/Delivery)"),
        ("stock_out", "Stock Out (Dispensed)"),
        ("adjustment", "Stock Adjustment"),
        ("wastage", "Wastage"),
        ("expired", "Expired Stock Removal"),
        ("transfer", "Transfer"),
    ]

    movement_id = models.BigAutoField(primary_key=True)
    item = models.ForeignKey(
        InventoryItem, on_delete=models.CASCADE, related_name="movements"
    )
    batch = models.ForeignKey(
        InventoryBatch,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="movements",
    )
    movement_type = models.CharField(max_length=20, choices=MOVEMENT_TYPE_CHOICES)
    quantity = models.IntegerField(
        help_text="Positive for stock in, negative for stock out"
    )
    movement_date = models.DateTimeField(auto_now_add=True)

    # Reference information
    reference_type = models.CharField(
        max_length=50, blank=True, help_text="prescription, purchase, adjustment, etc."
    )
    reference_id = models.CharField(max_length=255, blank=True)

    # Additional details
    notes = models.TextField(blank=True)
    performed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "inventory_movements"
        verbose_name = _("inventory movement")
        verbose_name_plural = _("inventory movements")
        ordering = ["-movement_date"]
        indexes = [
            models.Index(fields=["item", "movement_date"]),
            models.Index(fields=["movement_type", "movement_date"]),
            models.Index(fields=["reference_type", "reference_id"]),
        ]

    def __str__(self):
        return f"{self.movement_type} - {self.item.item_name} - {abs(self.quantity)}"

    def save(self, *args, **kwargs):
        from django.db import transaction

        # Update item stock level
        is_new = self._state.adding
        super().save(*args, **kwargs)

        if is_new:
            with transaction.atomic():
                # Lock the item row to prevent concurrent stock updates
                item = InventoryItem.objects.select_for_update().get(pk=self.item.pk)
                item.current_stock += self.quantity
                item.save(update_fields=["current_stock"])

                # Update batch quantity if applicable
                if self.batch:
                    batch = InventoryBatch.objects.select_for_update().get(
                        pk=self.batch.pk
                    )
                    if self.movement_type == "stock_in":
                        batch.quantity += abs(self.quantity)
                    else:
                        batch.quantity -= abs(self.quantity)
                    batch.save(update_fields=["quantity"])


class PurchaseOrder(models.Model):
    """
    Track purchase orders to suppliers
    """

    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("sent", "Sent to Supplier"),
        ("confirmed", "Confirmed"),
        ("received", "Received"),
        ("cancelled", "Cancelled"),
    ]

    po_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    po_number = models.CharField(max_length=50, unique=True, editable=False)
    supplier = models.ForeignKey(
        Supplier, on_delete=models.CASCADE, related_name="purchase_orders"
    )
    order_date = models.DateField(auto_now_add=True)
    expected_delivery_date = models.DateField(null=True, blank=True)
    actual_delivery_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")

    # Amounts
    total_amount = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal("0.00")
    )

    # Additional details
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "purchase_orders"
        verbose_name = _("purchase order")
        verbose_name_plural = _("purchase orders")
        ordering = ["-order_date"]

    def __str__(self):
        return f"{self.po_number} - {self.supplier.supplier_name}"

    def save(self, *args, **kwargs):
        if not self.po_number:
            self.po_number = self._generate_po_number()
        super().save(*args, **kwargs)

    def _generate_po_number(self):
        """Generate unique PO number"""
        from django.db.models import Max

        today = timezone.now().date()
        prefix = f"PO-{today.strftime('%Y%m%d')}"

        last_po = PurchaseOrder.objects.filter(po_number__startswith=prefix).aggregate(
            Max("po_number")
        )

        if last_po["po_number__max"]:
            last_number = int(last_po["po_number__max"].split("-")[-1])
            new_number = last_number + 1
        else:
            new_number = 1

        return f"{prefix}-{new_number:04d}"


class PurchaseOrderItem(models.Model):
    """
    Line items in purchase orders
    """

    po_item_id = models.BigAutoField(primary_key=True)
    purchase_order = models.ForeignKey(
        PurchaseOrder, on_delete=models.CASCADE, related_name="items"
    )
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE)
    quantity_ordered = models.IntegerField(validators=[MinValueValidator(1)])
    quantity_received = models.IntegerField(default=0)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2)
    total_cost = models.DecimalField(max_digits=10, decimal_places=2)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "purchase_order_items"
        verbose_name = _("purchase order item")
        verbose_name_plural = _("purchase order items")

    def __str__(self):
        return f"{self.item.item_name} x {self.quantity_ordered}"

    def save(self, *args, **kwargs):
        self.total_cost = self.quantity_ordered * self.unit_cost
        super().save(*args, **kwargs)

        # Update PO total
        self.purchase_order.total_amount = sum(
            item.total_cost for item in self.purchase_order.items.all()
        )
        self.purchase_order.save(update_fields=["total_amount"])

    def is_fully_received(self):
        return self.quantity_received >= self.quantity_ordered
