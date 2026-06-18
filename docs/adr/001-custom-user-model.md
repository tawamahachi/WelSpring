# ADR-001: Custom User Model (AbstractBaseUser)

## Status
Accepted

## Context
Django provides two base user classes: `AbstractUser` (which includes username, email, first_name, last_name, and Group/Permission fields) and `AbstractBaseUser` (which provides only password hashing and last_login).

WelSpring requires:
- A UUID primary key (`user_id`) instead of auto-incrementing integer
- A custom `role` field that drives the entire RBAC system
- Custom fields: `full_name`, `phone`, `two_factor_enabled`, `password_changed_at`, `failed_login_attempts`, `locked_until`
- Role-based permission methods (`can_prescribe()`, `can_dispense_medication()`, etc.)

## Decision
Use `AbstractBaseUser` with a custom user manager (`UserManager`) for full control over the user schema and authentication logic.

## Consequences
- **Pro**: Complete control over fields, no unused Django group/permission overhead
- **Pro**: UUID primary keys prevent ID enumeration attacks
- **Pro**: Role-based methods are cleaner than Django's permission system for clinic workflows
- **Con**: Must manually implement `create_user()` and `create_superuser()`
- **Con**: Cannot use Django's built-in `Group` and `Permission` models directly (we use our own `Permission` and `RolePermission` models instead)
