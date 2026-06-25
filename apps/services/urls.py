from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(
    r"medical-examinations",
    views.MedicalExaminationViewSet,
    basename="medical-examination",
)
router.register(
    r"ultrasound-scans", views.UltrasoundScanViewSet, basename="ultrasound-scan"
)
router.register(r"wound-care", views.WoundCareViewSet, basename="wound-care")
router.register(
    r"family-planning", views.FamilyPlanningViewSet, basename="family-planning"
)

urlpatterns = [
    path("", include(router.urls)),
]
