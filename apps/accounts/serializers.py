import logging

from django.contrib.auth import authenticate

from rest_framework import serializers

from .models import AuditLog, LoginHistory, Permission, RolePermission, User

logger = logging.getLogger("welspring")


class UserSerializer(serializers.ModelSerializer):
    """Serializer for User model"""

    class Meta:
        model = User
        fields = [
            "user_id",
            "username",
            "email",
            "full_name",
            "phone",
            "role",
            "is_active",
            "is_staff",
            "two_factor_enabled",
            "date_joined",
            "last_login",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "user_id",
            "date_joined",
            "last_login",
            "created_at",
            "updated_at",
        ]


class UserCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating new users"""

    password = serializers.CharField(
        write_only=True, min_length=8, style={"input_type": "password"}
    )
    password_confirm = serializers.CharField(
        write_only=True, min_length=8, style={"input_type": "password"}
    )

    class Meta:
        model = User
        fields = [
            "username",
            "email",
            "full_name",
            "phone",
            "role",
            "password",
            "password_confirm",
        ]

    def validate(self, data):
        if data["password"] != data["password_confirm"]:
            raise serializers.ValidationError({"password": "Passwords do not match"})
        return data

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        password = validated_data.pop("password")
        user = User.objects.create_user(**validated_data, password=password)
        return user


class PasswordChangeSerializer(serializers.Serializer):
    """Serializer for changing password"""

    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(
        required=True, write_only=True, min_length=8
    )

    def validate(self, data):
        if data["new_password"] != data["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password": "Passwords do not match"}
            )
        return data


class LoginSerializer(serializers.Serializer):
    """Serializer for user login"""

    username = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True, write_only=True, style={"input_type": "password"}
    )

    def validate(self, data):
        username = data.get("username")
        password = data.get("password")

        if username and password:
            # Check if user exists and is locked BEFORE authenticating
            try:
                user_obj = User.objects.get(username=username)
                if user_obj.is_account_locked():
                    logger.warning(f"Login attempt on locked account: {username}")
                    raise serializers.ValidationError(
                        "Account is temporarily locked due to too many failed attempts. "
                        "Please try again later."
                    )
            except User.DoesNotExist:
                pass  # Don't reveal whether username exists

            user = authenticate(username=username, password=password)

            if not user:
                # Record the failed attempt if user exists
                try:
                    user_obj = User.objects.get(username=username)
                    user_obj.record_failed_login()
                    remaining = max(0, 5 - user_obj.failed_login_attempts)
                    logger.warning(
                        f"Failed login attempt for {username} "
                        f"({user_obj.failed_login_attempts} total, {remaining} remaining)"
                    )
                except User.DoesNotExist:
                    pass  # Don't reveal whether username exists
                raise serializers.ValidationError("Invalid username or password")

            if not user.is_active:
                raise serializers.ValidationError("User account is disabled")
        else:
            raise serializers.ValidationError("Must include username and password")

        data["user"] = user
        return data


class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for audit logs"""

    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            "log_id",
            "user",
            "user_name",
            "action",
            "resource_type",
            "resource_id",
            "details",
            "ip_address",
            "user_agent",
            "timestamp",
        ]
        read_only_fields = [
            "log_id",
            "user",
            "user_name",
            "action",
            "resource_type",
            "resource_id",
            "details",
            "ip_address",
            "user_agent",
            "timestamp",
        ]


class LoginHistorySerializer(serializers.ModelSerializer):
    """Serializer for login history"""

    user_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = LoginHistory
        fields = [
            "login_id",
            "user",
            "user_name",
            "login_time",
            "logout_time",
            "ip_address",
            "user_agent",
            "success",
            "failure_reason",
        ]
        read_only_fields = [
            "login_id",
            "user",
            "user_name",
            "login_time",
            "logout_time",
            "ip_address",
            "user_agent",
            "success",
            "failure_reason",
        ]


class PermissionSerializer(serializers.ModelSerializer):
    """Serializer for permissions"""

    class Meta:
        model = Permission
        fields = [
            "permission_id",
            "code",
            "name",
            "description",
            "category",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["permission_id", "created_at", "updated_at"]


class RolePermissionSerializer(serializers.ModelSerializer):
    """Serializer for role-permission mappings"""

    permission = PermissionSerializer(read_only=True)

    class Meta:
        model = RolePermission
        fields = [
            "role_permission_id",
            "role",
            "permission",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["role_permission_id", "created_at", "updated_at"]


# Import Permission and RolePermission models
from .models import Permission, RolePermission
