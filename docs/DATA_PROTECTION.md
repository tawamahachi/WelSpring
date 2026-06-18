# Data Protection & Privacy Policy

## Overview

This document outlines how the WelSpring Clinic Management System handles Protected Health Information (PHI) and personal data, in alignment with Zimbabwe's Data Protection Act and healthcare data handling best practices.

## Data Classification Matrix

| Classification | Description | Examples | Controls |
|---------------|-------------|----------|----------|
| **Restricted** | PHI and highly sensitive data | National IDs, medical records, prescriptions, diagnoses | Encryption at rest + transit, audit logging, role-based access |
| **Confidential** | Sensitive business data | Billing records, payment details, staff credentials | Encryption in transit, role-based access, audit logging |
| **Internal** | Operational data | Appointment schedules, inventory levels, system logs | Authentication required, standard access controls |
| **Public** | Non-sensitive data | Service prices, clinic location, operating hours | No special controls |

## PHI Data Inventory

### Where PHI is Stored

| Data Element | Model | Fields | Classification |
|-------------|-------|--------|---------------|
| Patient Identity | `patients.Patient` | `first_name`, `last_name`, `national_id`, `passport_number` | Restricted |
| Contact Information | `patients.Patient` | `phone_primary`, `email`, `physical_address` | Restricted |
| Medical History | `emr.Visit` | `chief_complaint`, `diagnosis`, `vital_signs`, `treatment_notes` | Restricted |
| Prescriptions | `emr.Prescription` + `PrescriptionItem` | `medication_name`, `dosage`, `instructions` | Restricted |
| Lab Results | `emr.LabTest` | `results`, `results_file` | Restricted |
| Chronic Conditions | `emr.ChronicMonitoring` | `condition_type`, blood pressure, glucose readings | Restricted |
| Billing | `billing.Bill` + `Payment` | `bill_number`, `amount`, `payment_method` | Confidential |
| Communications | `communications.SMSLog` | `message_content`, `recipient_phone` | Restricted |

## Encryption Policy

### In Transit
- All production traffic MUST use TLS 1.2+ (HSTS enabled)
- Internal service communication uses TLS

### At Rest
- **Database**: PostgreSQL with Transparent Data Encryption (TDE) via filesystem-level encryption on the hosting platform
- **Application-level**: National ID and passport numbers are encrypted using Fernet symmetric encryption
- **Backups**: Must be encrypted using AES-256

### Key Management
- Encryption keys stored as environment variables, never committed to version control
- Key rotation procedure documented below

## Data Retention Schedule

| Data Type | Retention Period | Action After Expiry |
|-----------|-----------------|-------------------|
| Patient Records | 10 years from last visit | Anonymize or archive |
| Audit Logs | 7 years | Archive to cold storage |
| Login History | 2 years | Delete |
| SMS/Email Logs | 1 year | Delete |
| Session Data | 30 minutes (auto-expire) | Auto-deleted |
| Temporary Tokens | 24 hours | Auto-deleted |

## Access Controls

### Role-Based Access Matrix

| Resource | Admin | Doctor | Nurse | Receptionist | Pharmacist |
|----------|:-----:|:------:|:-----:|:------------:|:----------:|
| Patient Records (View) | ✅ | ✅ | ✅ | ❌ | ✅ |
| Patient Records (Edit) | ✅ | ✅ | ✅ | ❌ | ❌ |
| Prescriptions (Create) | ✅ | ✅ | ❌ | ❌ | ❌ |
| Prescriptions (Dispense) | ✅ | ❌ | ❌ | ❌ | ✅ |
| Billing (Manage) | ✅ | ❌ | ❌ | ✅ | ❌ |
| Inventory (Manage) | ✅ | ❌ | ❌ | ❌ | ✅ |
| Audit Logs | ✅ | ❌ | ❌ | ❌ | ❌ |
| User Management | ✅ | ❌ | ❌ | ❌ | ❌ |

### Audit Trail

All access to PHI is logged with:
- Who accessed the data (user ID, username)
- What was accessed (resource type, resource ID)
- When it was accessed (timestamp)
- From where (IP address, user agent)
- What action was performed (create, read, update, delete)

Audit logs are append-only and cannot be modified or deleted.

## Right to Deletion

### Patient Data Anonymization Procedure

1. Patient requests deletion in writing
2. Admin verifies identity and authorization
3. System anonymizes patient record:
   - Replace `first_name`, `last_name` with "ANONYMIZED"
   - Clear `national_id`, `passport_number`, `phone_primary`, `email`
   - Replace `physical_address` with "REMOVED"
   - Set `status` to "inactive"
4. Associated records (visits, prescriptions, bills) retain anonymized patient reference for legal compliance
5. Audit log entry created for the anonymization event

**Note**: Complete deletion of medical records may be prohibited by Zimbabwe law. Anonymization is preferred.

## Data Breach Notification Procedure

### Timeline
1. **Within 1 hour**: Incident identified and escalated to system administrator
2. **Within 24 hours**: Initial assessment and containment
3. **Within 72 hours**: Notification to relevant authorities and affected individuals
4. **Within 30 days**: Full incident report and remediation plan

### Containment Steps
1. Rotate `SECRET_KEY` immediately
2. Invalidate all authentication tokens
3. Force password reset for all users
4. Review and preserve audit logs
5. Identify scope of compromised data
6. Notify affected patients

## Backup & Recovery

### Backup Schedule
- **Hourly**: Transaction log backups
- **Daily**: Full database backup (encrypted, compressed)
- **Weekly**: Full system backup (database + media files)

### Recovery
- RTO (Recovery Time Objective): 4 hours
- RPO (Recovery Point Objective): 1 hour
- Regular recovery drills (quarterly)
