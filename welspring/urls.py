"""
URL configuration for Wellspring Clinic Management System
"""

from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularRedocView,
    SpectacularSwaggerView,
)
from rest_framework.permissions import IsAdminUser

import frontend.urls


# Custom protected API documentation views (only for authenticated admin users)
class ProtectedSchemaView(SpectacularAPIView):
    permission_classes = [IsAdminUser]


class ProtectedSwaggerView(SpectacularSwaggerView):
    permission_classes = [IsAdminUser]


class ProtectedRedocView(SpectacularRedocView):
    permission_classes = [IsAdminUser]


urlpatterns = [
    # Django Admin
    path("admin/", admin.site.urls),
    # Health Check - unauthenticated, for load balancer probes
    path("api/health/", include("health_check.urls")),
    # API Documentation - Protected (admin only in production)
    path("api/schema/", ProtectedSchemaView.as_view(), name="schema"),
    path(
        "api/docs/", ProtectedSwaggerView.as_view(url_name="schema"), name="swagger-ui"
    ),
    path("api/redoc/", ProtectedRedocView.as_view(url_name="schema"), name="redoc"),
    # API Authentication Endpoints
    path("api/token/", TokenObtainPairView.as_view(), name="token_obtain_pair"),
    path("api/token/refresh/", TokenRefreshView.as_view(), name="token_refresh"),
    # API Endpoints
    path("api/accounts/", include("apps.accounts.urls")),
    path("api/patients/", include("apps.patients.urls")),
    path("api/appointments/", include("apps.appointments.urls")),
    path("api/emr/", include("apps.emr.urls")),
    path("api/billing/", include("apps.billing.urls")),
    path("api/inventory/", include("apps.inventory.urls")),
    path("api/services/", include("apps.services.urls")),
    path("api/reports/", include("apps.reports.urls")),
    # DRF Auth (for browsable API) - only in DEBUG mode
]

# Only include browsable API auth in debug mode
if settings.DEBUG:
    urlpatterns.append(path("api-auth/", include("rest_framework.urls")))

# Add frontend URLs directly to avoid include() issues
urlpatterns += frontend.urls.urlpatterns

# Serve media files in development ONLY
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
