"""
Permission management models for role-based access control
"""

from django.db import models
from django.utils.translation import gettext_lazy as _


class Permission(models.Model):
    """
    Define available permissions in the system
    """

    permission_id = models.AutoField(primary_key=True)
    code = models.CharField(
        max_length=100, unique=True, help_text="Unique permission code"
    )
    name = models.CharField(max_length=255, help_text="Human-readable permission name")
    description = models.TextField(blank=True)
    category = models.CharField(
        max_length=100,
        help_text="Permission category (e.g., 'patient_records', 'billing')",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "permissions"
        verbose_name = _("permission")
        verbose_name_plural = _("permissions")
        ordering = ["category", "name"]

    def __str__(self):
        return f"{self.name} ({self.code})"


class RolePermission(models.Model):
    """
    Map permissions to roles
    """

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
        verbose_name = _("role permission")
        verbose_name_plural = _("role permissions")
        unique_together = ["role", "permission"]
        ordering = ["role", "permission"]

    def __str__(self):
        return f"{self.role} - {self.permission.name}"


def seed_default_permissions():
    """
    Create default permissions for the system
    """
    permissions_data = [
        # Patient Records
        (
            "view_patient_records",
            "View Patient Records",
            "View patient information and medical history",
            "patient_records",
        ),
        (
            "edit_patient_records",
            "Edit Patient Records",
            "Modify patient information and medical records",
            "patient_records",
        ),
        (
            "create_patients",
            "Register New Patients",
            "Register new patients in the system",
            "patient_records",
        ),
        (
            "delete_patients",
            "Delete Patient Records",
            "Remove patient records from the system",
            "patient_records",
        ),
        # Appointments
        (
            "view_appointments",
            "View Appointments",
            "View appointment schedules",
            "appointments",
        ),
        (
            "create_appointments",
            "Create Appointments",
            "Schedule new appointments",
            "appointments",
        ),
        (
            "edit_appointments",
            "Modify Appointments",
            "Change appointment details",
            "appointments",
        ),
        (
            "cancel_appointments",
            "Cancel Appointments",
            "Cancel scheduled appointments",
            "appointments",
        ),
        # Medications
        (
            "prescribe_medications",
            "Prescribe Medications",
            "Write and authorize prescriptions",
            "medications",
        ),
        (
            "dispense_medications",
            "Dispense Medications",
            "Dispense medications to patients",
            "medications",
        ),
        (
            "view_prescriptions",
            "View Prescriptions",
            "View patient prescriptions",
            "medications",
        ),
        # Billing
        ("view_bills", "View Bills", "View billing information", "billing"),
        ("create_bills", "Create Bills", "Generate new bills", "billing"),
        ("edit_bills", "Modify Bills", "Modify billing information", "billing"),
        (
            "process_payments",
            "Process Payments",
            "Accept and process patient payments",
            "billing",
        ),
        ("void_bills", "Void Bills", "Cancel or void bills", "billing"),
        # Inventory
        (
            "view_inventory",
            "View Inventory",
            "View inventory levels and items",
            "inventory",
        ),
        (
            "manage_inventory",
            "Manage Inventory",
            "Add, edit, and remove inventory items",
            "inventory",
        ),
        (
            "create_purchase_orders",
            "Create Purchase Orders",
            "Generate purchase orders",
            "inventory",
        ),
        # Reports
        (
            "view_reports",
            "View Reports",
            "Access system reports and analytics",
            "reports",
        ),
        (
            "export_reports",
            "Export Reports",
            "Export reports in various formats",
            "reports",
        ),
        # User Management
        ("view_users", "View Users", "View system user list", "user_management"),
        ("create_users", "Create Users", "Create new system users", "user_management"),
        ("edit_users", "Edit Users", "Modify user accounts", "user_management"),
        (
            "deactivate_users",
            "Deactivate Users",
            "Deactivate user accounts",
            "user_management",
        ),
        (
            "view_audit_logs",
            "View Audit Logs",
            "Access system audit logs",
            "user_management",
        ),
        (
            "view_login_history",
            "View Login History",
            "Access login history",
            "user_management",
        ),
        (
            "manage_permissions",
            "Manage Permissions",
            "Assign and revoke permissions",
            "user_management",
        ),
        # Queue Management
        (
            "manage_queue",
            "Manage Patient Queue",
            "Manage patient waiting queue",
            "queue",
        ),
        ("call_patients", "Call Patients", "Call patients from queue", "queue"),
    ]

    created_permissions = []
    for code, name, description, category in permissions_data:
        permission, created = Permission.objects.get_or_create(
            code=code,
            defaults={"name": name, "description": description, "category": category},
        )
        created_permissions.append(permission)

    return created_permissions


def seed_default_role_permissions():
    """
    Assign default permissions to roles
    """
    default_mappings = {
        "admin": [
            "view_patient_records",
            "edit_patient_records",
            "create_patients",
            "delete_patients",
            "view_appointments",
            "create_appointments",
            "edit_appointments",
            "cancel_appointments",
            "prescribe_medications",
            "dispense_medications",
            "view_prescriptions",
            "view_bills",
            "create_bills",
            "edit_bills",
            "process_payments",
            "void_bills",
            "view_inventory",
            "manage_inventory",
            "create_purchase_orders",
            "view_reports",
            "export_reports",
            "view_users",
            "create_users",
            "edit_users",
            "deactivate_users",
            "view_audit_logs",
            "view_login_history",
            "manage_permissions",
            "manage_queue",
            "call_patients",
        ],
        "doctor": [
            "view_patient_records",
            "edit_patient_records",
            "create_patients",
            "view_appointments",
            "create_appointments",
            "edit_appointments",
            "prescribe_medications",
            "view_prescriptions",
            "view_bills",
            "view_inventory",
            "view_reports",
            "manage_queue",
            "call_patients",
        ],
        "nurse": [
            "view_patient_records",
            "edit_patient_records",
            "create_patients",
            "view_appointments",
            "create_appointments",
            "edit_appointments",
            "view_prescriptions",
            "view_bills",
            "view_inventory",
            "manage_queue",
            "call_patients",
        ],
        "receptionist": [
            "view_patient_records",
            "create_patients",
            "view_appointments",
            "create_appointments",
            "edit_appointments",
            "cancel_appointments",
            "view_bills",
            "create_bills",
            "edit_bills",
            "process_payments",
            "view_inventory",
            "manage_queue",
            "call_patients",
        ],
        "pharmacist": [
            "view_patient_records",
            "view_appointments",
            "dispense_medications",
            "view_prescriptions",
            "view_bills",
            "view_inventory",
            "manage_inventory",
            "create_purchase_orders",
        ],
    }

    for role, permission_codes in default_mappings.items():
        for code in permission_codes:
            try:
                permission = Permission.objects.get(code=code)
                RolePermission.objects.get_or_create(
                    role=role, permission=permission, defaults={"is_active": True}
                )
            except Permission.DoesNotExist:
                # Use logger instead of print for production
                import logging

                logger = logging.getLogger("welspring")
                logger.warning(f"Permission {code} not found")
