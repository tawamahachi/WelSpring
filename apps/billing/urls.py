from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"bills", views.BillViewSet, basename="bill")
router.register(r"payments", views.PaymentViewSet, basename="payment")
router.register(
    r"medical-aid-claims", views.MedicalAidClaimViewSet, basename="medical-aid-claim"
)
router.register(r"service-prices", views.ServicePriceViewSet, basename="service-price")

urlpatterns = [
    path("", include(router.urls)),
]
