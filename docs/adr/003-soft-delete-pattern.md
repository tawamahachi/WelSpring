# ADR-003: Soft Delete Pattern

## Status
Accepted

## Context
In a healthcare system, deleting records is problematic:
- Medical records have legal retention requirements
- Audit trails must reference the original data
- Billing records are needed for financial reporting
- Accidental deletion of patient data could be catastrophic

## Decision
Implement soft-delete via a `status` field (set to `inactive`) instead of actual database deletion:
- `Patient.status` → set to `"inactive"` on "delete"
- `User.is_active` → set to `False` on "delete" (Django convention)
- `Bill.status` → set to `"cancelled"` (not deleted)

The `destroy()` method on ViewSets overrides the default deletion behavior.

## Consequences
- **Pro**: Data is never lost — all records remain queryable by admins
- **Pro**: Audit trail integrity is maintained
- **Pro**: Compliant with medical record retention requirements
- **Pro**: Easy to "undelete" — just change status back
- **Con**: Queries must filter by `status=active` / `is_active=True` to exclude "deleted" records
- **Con**: Database grows over time — consider archiving strategy for very old records
