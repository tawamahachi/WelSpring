# ADR-002: Role-Based Access Control Implementation

## Status
Accepted

## Context
Healthcare applications require strict access control. Doctors should be able to prescribe but not dispense. Pharmacists can dispense but not prescribe. Receptionists manage billing but cannot view clinical records.

Django's built-in Group/Permission system was considered but is designed for object-level permissions and requires complex group assignments.

## Decision
Implement RBAC through:
1. A `role` field on the `User` model with choices: `admin`, `doctor`, `nurse`, `receptionist`, `pharmacist`
2. Role-checking methods on the User model: `can_prescribe()`, `can_dispense_medication()`, `can_view_patient_records()`, etc.
3. Custom DRF permission classes in `welspring/permissions.py`: `IsAdmin`, `IsDoctor`, `CanPrescribe`, `CanDispenseMedication`, etc.
4. A separate `Permission` and `RolePermission` model for fine-grained, database-managed permissions

## Consequences
- **Pro**: Simple, explicit, and easy to audit — each permission class is self-documenting
- **Pro**: No complex group/permission table joins
- **Pro**: `RolePermission` model allows runtime permission changes without code deployment
- **Con**: Adding new roles requires updating User model methods
- **Con**: Object-level permissions (e.g., "doctor can only see their own patients") are not currently implemented
