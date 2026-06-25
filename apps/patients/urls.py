from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"patients", views.PatientViewSet, basename="patient")
router.register(r"documents", views.PatientDocumentViewSet, basename="patient-document")
router.register(r"notes", views.PatientNoteViewSet, basename="patient-note")

urlpatterns = [
    path("", include(router.urls)),
]
