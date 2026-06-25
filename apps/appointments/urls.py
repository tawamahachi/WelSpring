from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"appointments", views.AppointmentViewSet, basename="appointment")
router.register(r"queue", views.QueueViewSet, basename="queue")
router.register(
    r"reminders", views.AppointmentReminderViewSet, basename="appointment-reminder"
)

urlpatterns = [
    path("", include(router.urls)),
]
