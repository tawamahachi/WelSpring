from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"visits", views.VisitViewSet, basename="visit")
router.register(r"prescriptions", views.PrescriptionViewSet, basename="prescription")
router.register(
    r"chronic-monitoring", views.ChronicMonitoringViewSet, basename="chronic-monitoring"
)
router.register(r"lab-tests", views.LabTestViewSet, basename="lab-test")
router.register(r"referrals", views.ReferralViewSet, basename="referral")

urlpatterns = [
    path("", include(router.urls)),
]
