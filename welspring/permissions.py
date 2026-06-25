"""
Common permission classes for API endpoints
"""

from rest_framework import permissions


class IsAdmin(permissions.BasePermission):
    """Allow access only to admin users"""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "admin"
        )


class IsDoctor(permissions.BasePermission):
    """Allow access only to doctors"""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "doctor"
        )


class IsDoctorOrNurse(permissions.BasePermission):
    """Allow access to doctors and nurses"""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role in ["doctor", "nurse"]
        )


class IsReceptionist(permissions.BasePermission):
    """Allow access only to receptionists"""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "receptionist"
        )


class IsPharmacist(permissions.BasePermission):
    """Allow access only to pharmacists"""

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.user.role == "pharmacist"
        )


class CanViewPatientRecords(permissions.BasePermission):
    """
    Permission to view patient records
    Allowed: admin, doctor, nurse, pharmacist, receptionist
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.user.can_view_patient_records()


class CanRegisterPatient(permissions.BasePermission):
    """
    Permission for patient demographics / registration (NOT clinical EMR).
    View: admin, doctor, nurse, pharmacist, receptionist (front desk included).
    Write (register/edit demographics): admin, doctor, nurse, receptionist.
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        if request.method in permissions.SAFE_METHODS:
            return request.user.can_access_demographics()
        return request.user.can_register_patients()


class CanEditPatientRecords(permissions.BasePermission):
    """
    Permission to edit patient records
    Allowed: admin, doctor, nurse
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        # Read-only methods allowed for all who can view
        if request.method in permissions.SAFE_METHODS:
            return request.user.can_view_patient_records()

        # Write methods only for those who can edit
        return request.user.can_edit_patient_records()


class CanPrescribe(permissions.BasePermission):
    """
    Permission to create prescriptions
    Allowed: admin, doctor only
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        if request.method in permissions.SAFE_METHODS:
            return request.user.can_view_patient_records()

        return request.user.can_prescribe()


class CanDispenseMedication(permissions.BasePermission):
    """
    Permission to dispense medication
    Allowed: admin, pharmacist
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False
        return request.user.can_dispense_medication()


class CanManageBilling(permissions.BasePermission):
    """
    Permission to manage billing
    Allowed: admin, receptionist
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        if request.method in permissions.SAFE_METHODS:
            return True  # Everyone can view bills

        return request.user.can_manage_billing()


class CanCreateServiceVisit(permissions.BasePermission):
    """
    Permission to create visits for services (medical exams, ultrasounds, etc.)
    Allowed: admin, doctor, nurse, receptionist (for service registration)
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        # Read-only methods allowed for clinical staff
        if request.method in permissions.SAFE_METHODS:
            return request.user.can_view_patient_records()

        # Creating visits for services is allowed for clinical staff and receptionists
        return request.user.role in ["admin", "doctor", "nurse", "receptionist"]


class CanManageInventory(permissions.BasePermission):
    """
    Permission to manage inventory
    Allowed: admin, pharmacist
    """

    def has_permission(self, request, view):
        if not (request.user and request.user.is_authenticated):
            return False

        if request.method in permissions.SAFE_METHODS:
            return True  # Everyone can view inventory

        return request.user.can_manage_inventory()


class ReadOnly(permissions.BasePermission):
    """
    Read-only permission for any authenticated user
    """

    def has_permission(self, request, view):
        return (
            request.user
            and request.user.is_authenticated
            and request.method in permissions.SAFE_METHODS
        )
