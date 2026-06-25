from django.urls import include, path

from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r"users", views.UserViewSet, basename="user")
router.register(r"auth", views.AuthViewSet, basename="auth")
router.register(r"audit-logs", views.AuditLogViewSet, basename="auditlog")
router.register(r"login-history", views.LoginHistoryViewSet, basename="loginhistory")
router.register(r"permissions", views.PermissionViewSet, basename="permission")
router.register(
    r"role-permissions", views.RolePermissionViewSet, basename="rolepermission"
)

urlpatterns = [
    path("", include(router.urls)),
]
