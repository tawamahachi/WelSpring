import logging

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from django.contrib.auth import login, logout
from django.utils import timezone

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from welspring.permissions import IsAdmin
from welspring.utils import get_client_ip

from .models import AuditLog, LoginHistory, Permission, RolePermission, User
from .serializers import (
    AuditLogSerializer,
    LoginHistorySerializer,
    LoginSerializer,
    PasswordChangeSerializer,
    PermissionSerializer,
    RolePermissionSerializer,
    UserCreateSerializer,
    UserSerializer,
)

logger = logging.getLogger("welspring")


class UserViewSet(viewsets.ModelViewSet):
    """
    API endpoint for user management

    list: Get all users (admin only)
    create: Create new user (admin only)
    retrieve: Get user details
    update: Update user
    partial_update: Partially update user
    destroy: Deactivate user (admin only)
    me: Get current user's details
    change_password: Change user password
    """

    queryset = User.objects.all()
    permission_classes = [IsAuthenticated]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "email", "full_name"]
    ordering_fields = ["created_at", "full_name", "username"]
    ordering = ["-created_at"]

    def get_serializer_class(self):
        if self.action == "create":
            return UserCreateSerializer
        return UserSerializer

    def get_permissions(self):
        """
        Admin only for list, create, destroy
        Authenticated users can view their own details
        """
        if self.action in ["list", "create", "destroy"]:
            return [IsAdmin()]
        return [IsAuthenticated()]

    def destroy(self, request, *args, **kwargs):
        """Deactivate user instead of deleting"""
        user = self.get_object()
        user.is_active = False
        user.save()
        return Response(
            {"message": "User deactivated successfully"}, status=status.HTTP_200_OK
        )

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def me(self, request):
        """Get current user's details"""
        serializer = self.get_serializer(request.user)
        return Response(serializer.data)

    @action(detail=True, methods=["post"], permission_classes=[IsAuthenticated])
    def change_password(self, request, pk=None):
        """Change user password"""
        user = self.get_object()

        # Users can only change their own password unless admin
        if request.user.user_id != user.user_id and request.user.role != "admin":
            return Response(
                {"error": "You can only change your own password"},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = PasswordChangeSerializer(data=request.data)
        if serializer.is_valid():
            # Verify old password
            if not user.check_password(serializer.validated_data["old_password"]):
                return Response(
                    {"error": "Old password is incorrect"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Set new password
            user.set_password(serializer.validated_data["new_password"])
            user.password_changed_at = timezone.now()
            user.save()

            return Response(
                {"message": "Password changed successfully"}, status=status.HTTP_200_OK
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AuthViewSet(viewsets.ViewSet):
    """
    API endpoint for authentication

    login: Login user and get auth token
    logout: Logout user
    """

    permission_classes = [AllowAny]

    @action(detail=False, methods=["post"])
    def login(self, request):
        """Login user and return auth token"""
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]

            # Reset failed login attempts on successful login
            user.reset_failed_login_attempts()

            # Issue short-lived JWT access + rotating refresh token.
            # (Replaces the old non-expiring DRF authtoken.)
            refresh = RefreshToken.for_user(user)

            # Update last login
            user.last_login = timezone.now()
            user.save(update_fields=["last_login"])

            # Log login
            LoginHistory.objects.create(
                user=user,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                success=True,
            )

            # Log to audit trail
            AuditLog.objects.create(
                user=user,
                action="login",
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
            )

            # Login to session (server-rendered frontend uses session auth)
            login(request, user)

            return Response(
                {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                    "user_id": user.user_id,
                    "username": user.username,
                    "email": user.email,
                    "full_name": user.full_name,
                    "role": user.role,
                }
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["post"], permission_classes=[IsAuthenticated])
    def logout(self, request):
        """Logout user. Blacklists the supplied refresh token and clears the session."""
        # Blacklist the refresh token so it can no longer be used to mint new access tokens.
        refresh_token = request.data.get("refresh")
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                pass  # Already expired/blacklisted/invalid — nothing to do

        # Log logout
        AuditLog.objects.create(
            user=request.user,
            action="logout",
            ip_address=get_client_ip(request),
            user_agent=request.META.get("HTTP_USER_AGENT", ""),
        )

        # Logout from session
        logout(request)

        return Response(
            {"message": "Successfully logged out"}, status=status.HTTP_200_OK
        )


class AuditLogViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for viewing audit logs (read-only, admin only)

    list: Get all audit logs
    retrieve: Get specific audit log
    """

    queryset = AuditLog.objects.all()
    serializer_class = AuditLogSerializer
    permission_classes = [IsAdmin]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["user", "action", "resource_type"]
    search_fields = ["resource_id", "details"]
    ordering_fields = ["timestamp"]
    ordering = ["-timestamp"]


class LoginHistoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for viewing login history (read-only)

    list: Get all login history (admin only)
    retrieve: Get specific login record
    my_history: Get current user's login history
    """

    queryset = LoginHistory.objects.all()
    serializer_class = LoginHistorySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["user", "success"]
    ordering_fields = ["login_time"]
    ordering = ["-login_time"]

    def get_permissions(self):
        """Admin for list, authenticated for my_history"""
        if self.action == "list":
            return [IsAdmin()]
        return [IsAuthenticated()]

    @action(detail=False, methods=["get"], permission_classes=[IsAuthenticated])
    def my_history(self, request):
        """Get current user's login history"""
        queryset = self.queryset.filter(user=request.user)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = self.get_serializer(queryset, many=True)
        return Response(serializer.data)


class PermissionViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint for viewing permissions (read-only, admin only)
    """

    queryset = Permission.objects.all()
    serializer_class = PermissionSerializer
    permission_classes = [IsAdmin]
    pagination_class = None
    ordering = ["category", "name"]


class RolePermissionViewSet(viewsets.ModelViewSet):
    """
    API endpoint for managing role-permission mappings (admin only)
    """

    queryset = RolePermission.objects.all()
    serializer_class = RolePermissionSerializer
    permission_classes = [IsAdmin]
    pagination_class = None
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ["role", "is_active"]

    @action(detail=False, methods=["post"])
    def bulk_update(self, request):
        """Bulk update role permissions"""
        role = request.data.get("role")
        permission_codes = request.data.get("permissions", [])

        if not role:
            return Response(
                {"error": "Role is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # Deactivate all current permissions for this role
            RolePermission.objects.filter(role=role).update(is_active=False)

            # Activate selected permissions
            for code in permission_codes:
                permission = Permission.objects.get(code=code)
                RolePermission.objects.update_or_create(
                    role=role, permission=permission, defaults={"is_active": True}
                )

            return Response(
                {"message": "Permissions updated successfully"},
                status=status.HTTP_200_OK,
            )
        except Permission.DoesNotExist:
            return Response(
                {"error": "Invalid permission code"}, status=status.HTTP_400_BAD_REQUEST
            )
        except Exception:
            # Don't leak internal exception details to the client.
            logger.exception("Bulk role-permission update failed")
            return Response(
                {"error": "An unexpected error occurred while updating permissions."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
