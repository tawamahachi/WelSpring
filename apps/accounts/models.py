import uuid

from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class Permission(models.Model):
    """Define available permissions in the system"""

    permission_id = models.AutoField(primary_key=True)
    code = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "permissions"
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class RolePermission(models.Model):
    """Map permissions to roles"""

    ROLE_CHOICES = [
        ("admin", "Administrator"),
        ("doctor", "Doctor"),
        ("nurse", "Nurse"),
        ("receptionist", "Receptionist"),
        ("pharmacist", "Pharmacist/Dispenser"),
    ]

    role_permission_id = models.AutoField(primary_key=True)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    permission = models.ForeignKey(
        Permission, on_delete=models.CASCADE, related_name="role_assignments"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "role_permissions"
        unique_together = ["role", "permission"]
        ordering = ["role", "permission"]

    def __str__(self):
        return f"{self.role} - {self.permission.name}"


class UserManager(BaseUserManager):
    """Custom user manager for email-based authentication"""

    def create_user(self, username, email, password=None, **extra_fields):
        """Create and save a regular user"""
        if not email:
            raise ValueError(_("The Email field must be set"))
        if not username:
            raise ValueError(_("The Username field must be set"))

        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        # Stamp the password age so brand-new accounts aren't treated as
        # immediately "expired" by is_password_expired() (NULL == expired).
        if not user.password_changed_at:
            user.password_changed_at = timezone.now()
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        """Create and save a superuser"""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", "admin")

        if extra_fields.get("is_staff") is not True:
            raise ValueError(_("Superuser must have is_staff=True."))
        if extra_fields.get("is_superuser") is not True:
            raise ValueError(_("Superuser must have is_superuser=True."))

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """
    Custom User model for Wellspring Clinic staff
    Supports role-based access control and audit logging
    """

    ROLE_CHOICES = [
        ("admin", "Administrator"),
        ("doctor", "Doctor"),
        ("nurse", "Nurse"),
        ("receptionist", "Receptionist"),
        ("pharmacist", "Pharmacist/Dispenser"),
    ]

    user_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(_("username"), max_length=150, unique=True)
    email = models.EmailField(_("email address"), unique=True)
    full_name = models.CharField(_("full name"), max_length=255)
    phone = models.CharField(_("phone number"), max_length=20, blank=True)
    role = models.CharField(_("role"), max_length=20, choices=ROLE_CHOICES)

    # Status fields
    is_active = models.BooleanField(_("active"), default=True)
    is_staff = models.BooleanField(_("staff status"), default=True)
    is_superuser = models.BooleanField(_("superuser status"), default=False)

    # Password and security
    password_changed_at = models.DateTimeField(
        _("password changed at"), null=True, blank=True
    )
    failed_login_attempts = models.IntegerField(_("failed login attempts"), default=0)
    locked_until = models.DateTimeField(_("locked until"), null=True, blank=True)
    two_factor_enabled = models.BooleanField(
        _("two-factor authentication enabled"), default=False
    )

    # Timestamps
    date_joined = models.DateTimeField(_("date joined"), default=timezone.now)
    last_login = models.DateTimeField(_("last login"), null=True, blank=True)
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "username"
    REQUIRED_FIELDS = ["email", "full_name", "role"]

    class Meta:
        db_table = "users"
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["username"]),
            models.Index(fields=["email"]),
            models.Index(fields=["role"]),
            models.Index(fields=["is_active"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.username})"

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.username

    def is_password_expired(self):
        """Check if password has expired (90 days)"""
        if not self.password_changed_at:
            return True

        from django.conf import settings

        expiry_days = getattr(settings, "PASSWORD_EXPIRY_DAYS", 90)
        expiry_date = self.password_changed_at + timezone.timedelta(days=expiry_days)
        return timezone.now() > expiry_date

    def is_account_locked(self):
        """Check if account is locked due to failed login attempts"""
        if self.locked_until and timezone.now() < self.locked_until:
            return True
        return False

    def record_failed_login(self):
        """Record failed login attempt and lock account if necessary"""
        # If a previous lockout has already expired, start counting fresh so a single
        # late attempt doesn't immediately re-lock the account at the stale count.
        if self.locked_until and timezone.now() >= self.locked_until:
            self.failed_login_attempts = 0
            self.locked_until = None
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= 5:
            # Lock account for 15 minutes
            self.locked_until = timezone.now() + timezone.timedelta(minutes=15)
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    def reset_failed_login_attempts(self):
        """Reset failed login attempts after successful login"""
        self.failed_login_attempts = 0
        self.locked_until = None
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    # Permission checks
    def has_module_perms(self, app_label):
        """Check if user has permissions for app module"""
        return self.is_active and self.is_staff

    def can_view_patient_records(self):
        """Can view CLINICAL patient records (EMR: visits, diagnoses, labs, prescriptions).
        Receptionists are excluded — they are front-desk only (see can_access_demographics).
        """
        return self.role in ["admin", "doctor", "nurse", "pharmacist"]

    def can_edit_patient_records(self):
        """Can edit CLINICAL patient records."""
        return self.role in ["admin", "doctor", "nurse"]

    def can_access_demographics(self):
        """Can view patient demographics/registration data (name, contact, medical aid).
        Front-desk receptionists are included; this does NOT grant clinical EMR access.
        """
        return self.role in ["admin", "doctor", "nurse", "pharmacist", "receptionist"]

    def can_register_patients(self):
        """Can create/edit patient demographic records (registration)."""
        return self.role in ["admin", "doctor", "nurse", "receptionist"]

    def can_prescribe(self):
        """Check if user can prescribe medication"""
        return self.role in ["admin", "doctor"]

    def can_dispense_medication(self):
        """Check if user can dispense medication"""
        return self.role in ["admin", "pharmacist"]

    def can_manage_billing(self):
        """Check if user can manage billing"""
        return self.role in ["admin", "receptionist"]

    def can_manage_inventory(self):
        """Check if user can manage inventory"""
        return self.role in ["admin", "pharmacist"]

    def can_view_reports(self):
        """Check if user can view reports"""
        return self.role in ["admin", "doctor"]


class AuditLog(models.Model):
    """
    Audit log for tracking all user actions in the system
    Required for compliance and security
    """

    ACTION_CHOICES = [
        ("view", "View"),
        ("create", "Create"),
        ("update", "Update"),
        ("delete", "Delete"),
        ("login", "Login"),
        ("logout", "Logout"),
        ("login_failed", "Login Failed"),
        ("password_change", "Password Change"),
        ("export", "Export Data"),
    ]

    log_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name="audit_logs"
    )
    action = models.CharField(max_length=20, choices=ACTION_CHOICES)
    resource_type = models.CharField(
        max_length=100, blank=True
    )  # e.g., 'patient', 'visit', 'prescription'
    resource_id = models.CharField(max_length=255, blank=True)
    details = models.JSONField(default=dict, blank=True)  # Additional action details
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    timestamp = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = "audit_logs"
        verbose_name = _("audit log")
        verbose_name_plural = _("audit logs")
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["user", "timestamp"]),
            models.Index(fields=["action", "timestamp"]),
            models.Index(fields=["resource_type", "resource_id"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.action} - {self.resource_type} - {self.timestamp}"


class LoginHistory(models.Model):
    """Track login history for security monitoring"""

    login_id = models.BigAutoField(primary_key=True)
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="login_history"
    )
    login_time = models.DateTimeField(auto_now_add=True)
    logout_time = models.DateTimeField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    session_key = models.CharField(max_length=255, blank=True)
    success = models.BooleanField(default=True)
    failure_reason = models.TextField(blank=True)

    class Meta:
        db_table = "login_history"
        verbose_name = _("login history")
        verbose_name_plural = _("login histories")
        ordering = ["-login_time"]
        indexes = [
            models.Index(fields=["user", "login_time"]),
            models.Index(fields=["ip_address", "login_time"]),
        ]

    def __str__(self):
        return f"{self.user} - {self.login_time}"
