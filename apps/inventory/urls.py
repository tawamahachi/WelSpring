from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"suppliers", views.SupplierViewSet, basename="supplier")
router.register(r"items", views.InventoryItemViewSet, basename="inventory-item")
router.register(r"batches", views.InventoryBatchViewSet, basename="inventory-batch")
router.register(
    r"movements", views.InventoryMovementViewSet, basename="inventory-movement"
)
router.register(
    r"purchase-orders", views.PurchaseOrderViewSet, basename="purchase-order"
)

urlpatterns = [
    path("", include(router.urls)),
]
