# Appointments & Queue Management API - Complete Guide

## 🎉 NEW: Appointments API is READY!

The Appointments & Queue Management API is now complete and fully functional!

**Base URL:** http://localhost:8000/api/appointments/

---

## ✅ Available Endpoints

### 1. **Appointment Management** (`/api/appointments/appointments/`)

#### Standard CRUD Operations
```
GET    /api/appointments/appointments/              # List all appointments
POST   /api/appointments/appointments/              # Create new appointment
GET    /api/appointments/appointments/{id}/         # Get appointment details
PUT    /api/appointments/appointments/{id}/         # Update appointment
PATCH  /api/appointments/appointments/{id}/         # Partial update
DELETE /api/appointments/appointments/{id}/         # Cancel appointment
```

#### Custom Appointment Actions
```
GET    /api/appointments/appointments/today/        # Get today's appointments
GET    /api/appointments/appointments/upcoming/     # Get upcoming appointments (next 7 days)
GET    /api/appointments/appointments/stats/        # Get appointment statistics
POST   /api/appointments/appointments/{id}/check_in/     # Check in patient
POST   /api/appointments/appointments/{id}/reschedule/   # Reschedule appointment
```

---

### 2. **Queue Management** (`/api/appointments/queue/`)

#### Queue Operations
```
GET    /api/appointments/queue/                     # List all queue entries
GET    /api/appointments/queue/{id}/                # Get queue entry details
POST   /api/appointments/queue/                     # Create queue entry (walk-in)
PUT    /api/appointments/queue/{id}/                # Update queue entry
DELETE /api/appointments/queue/{id}/                # Remove from queue
```

#### Queue Management Actions
```
GET    /api/appointments/queue/current/             # Get current queue (today's waiting)
GET    /api/appointments/queue/today_stats/         # Get today's queue statistics
POST   /api/appointments/queue/call_next/           # Call next patient in queue
POST   /api/appointments/queue/{id}/call_patient/   # Call specific patient
POST   /api/appointments/queue/{id}/start_service/  # Mark service as in progress
POST   /api/appointments/queue/{id}/complete_service/  # Mark service as completed
```

---

### 3. **Appointment Reminders** (`/api/appointments/reminders/`)

```
GET    /api/appointments/reminders/                 # List all reminders
GET    /api/appointments/reminders/{id}/            # Get reminder details
```

---

## 📝 Usage Examples

### 1. Create a New Appointment

**Request:**
```bash
curl -X POST http://localhost:8000/api/appointments/appointments/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Token YOUR_TOKEN" \
  -d '{
    "patient": "patient-uuid-here",
    "appointment_date": "2025-12-05",
    "appointment_time": "10:30:00",
    "service_type": "consultation",
    "practitioner": "doctor-uuid-here",
    "notes": "Follow-up visit",
    "is_walk_in": false
  }'
```

**Response:**
```json
{
  "appointment_id": "uuid-here",
  "patient": "patient-uuid",
  "patient_name": "John Doe",
  "patient_phone": "0771234567",
  "appointment_date": "2025-12-05",
  "appointment_time": "10:30:00",
  "service_type": "consultation",
  "practitioner": "doctor-uuid",
  "practitioner_name": "Dr. Smith",
  "status": "scheduled",
  "is_walk_in": false,
  "notes": "Follow-up visit"
}
```

---

### 2. Get Today's Appointments

**Request:**
```bash
curl "http://localhost:8000/api/appointments/appointments/today/" \
  -H "Authorization: Token YOUR_TOKEN"

# Filter by practitioner
curl "http://localhost:8000/api/appointments/appointments/today/?practitioner=doctor-uuid" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
{
  "count": 12,
  "results": [
    {
      "appointment_id": "uuid",
      "patient_name": "John Doe",
      "patient_number": "WS-20251201-0001",
      "appointment_date": "2025-12-01",
      "appointment_time": "09:00:00",
      "service_type": "consultation",
      "practitioner_name": "Dr. Smith",
      "status": "scheduled"
    },
    ...
  ]
}
```

---

### 3. Check In Patient

**Request:**
```bash
curl -X POST "http://localhost:8000/api/appointments/appointments/{id}/check_in/" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
{
  "message": "Patient checked in successfully",
  "queue_number": 5
}
```

**What Happens:**
- Appointment status → "checked_in"
- Patient added to queue automatically
- Queue number assigned

---

### 4. View Current Queue

**Request:**
```bash
curl "http://localhost:8000/api/appointments/queue/current/" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
[
  {
    "queue_id": 123,
    "queue_number": 3,
    "patient_name": "Jane Smith",
    "service_type": "consultation",
    "priority": "normal",
    "status": "waiting",
    "wait_time": "15 min",
    "estimated_wait_minutes": 25
  },
  {
    "queue_id": 124,
    "queue_number": 4,
    "patient_name": "Bob Johnson",
    "service_type": "chronic_care",
    "priority": "urgent",
    "status": "waiting",
    "wait_time": "8 min",
    "estimated_wait_minutes": 10
  }
]
```

---

### 5. Call Next Patient

**Request:**
```bash
curl -X POST "http://localhost:8000/api/appointments/queue/call_next/" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
{
  "message": "Patient called successfully",
  "queue": {
    "queue_id": 123,
    "queue_number": 3,
    "patient_name": "Jane Smith",
    "status": "called",
    "called_at": "2025-12-01 10:35:22"
  }
}
```

**Smart Queue Logic:**
- Prioritizes "urgent" patients first
- Then processes by arrival time (FIFO)
- Updates queue status automatically

---

### 6. Get Appointment Statistics

**Request:**
```bash
curl "http://localhost:8000/api/appointments/appointments/stats/" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
{
  "today": {
    "total": 15,
    "scheduled": 8,
    "confirmed": 2,
    "checked_in": 3,
    "completed": 4,
    "no_show": 1,
    "walk_ins": 5
  },
  "upcoming_7_days": 42
}
```

---

### 7. Get Queue Statistics

**Request:**
```bash
curl "http://localhost:8000/api/appointments/queue/today_stats/" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Response:**
```json
{
  "total_patients": 20,
  "waiting": 5,
  "called": 1,
  "in_progress": 2,
  "completed": 12,
  "urgent": 3,
  "average_wait_time_minutes": 18.5
}
```

---

### 8. Reschedule Appointment

**Request:**
```bash
curl -X POST "http://localhost:8000/api/appointments/appointments/{id}/reschedule/" \
  -H "Content-Type: application/json" \
  -H "Authorization: Token YOUR_TOKEN" \
  -d '{
    "appointment_date": "2025-12-10",
    "appointment_time": "14:00:00"
  }'
```

**Response:**
```json
{
  "message": "Appointment rescheduled successfully",
  "appointment": {
    "appointment_id": "uuid",
    "appointment_date": "2025-12-10",
    "appointment_time": "14:00:00",
    "status": "rescheduled",
    ...
  }
}
```

---

### 9. Search & Filter Appointments

**Search by patient:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?search=John" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Filter by service type:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?service_type=chronic_care" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Filter by practitioner:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?practitioner=doctor-uuid" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Filter by status:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?status=scheduled" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Filter by date:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?appointment_date=2025-12-05" \
  -H "Authorization: Token YOUR_TOKEN"
```

**Combine filters:**
```bash
curl "http://localhost:8000/api/appointments/appointments/?service_type=consultation&status=scheduled&appointment_date=2025-12-05" \
  -H "Authorization: Token YOUR_TOKEN"
```

---

## 🔄 Complete Queue Workflow

### Typical Queue Flow:

1. **Patient Arrives**
   - **If has appointment**: Check in via `/appointments/{id}/check_in/`
   - **If walk-in**: Create queue entry directly via `POST /queue/`

2. **Patient Waits**
   - Status: `waiting`
   - System calculates estimated wait time
   - Display on queue screen: `GET /queue/current/`

3. **Call Patient**
   - Receptionist/Nurse: `POST /queue/call_next/`
   - Or call specific: `POST /queue/{id}/call_patient/`
   - Status: `waiting` → `called`

4. **Start Service**
   - Doctor/Nurse starts consultation
   - `POST /queue/{id}/start_service/`
   - Status: `called` → `in_progress`

5. **Complete Service**
   - Consultation finished
   - `POST /queue/{id}/complete_service/`
   - Status: `in_progress` → `completed`
   - If appointment exists, it's marked as `completed` too

---

## 🎯 Key Features

### ✅ Smart Appointment Scheduling
- **Conflict Detection**: Prevents double-booking practitioners
- **30-minute buffer**: Checks for overlapping appointments
- **Service Types**: Support for all clinic services
- **Walk-in Support**: Handle both scheduled and walk-in patients

### ✅ Intelligent Queue Management
- **Auto Queue Numbers**: Daily reset, sequential numbering
- **Priority Queue**: Urgent patients processed first
- **Wait Time Calculation**: Real-time and estimated
- **Status Tracking**: Complete workflow from waiting to completed

### ✅ Appointment Features
- **Check-in**: One-click patient check-in
- **Rescheduling**: Easy appointment rescheduling
- **Cancellation**: Soft delete with reason tracking
- **SMS Reminders**: Track reminder delivery (ready for Africa's Talking)

### ✅ Statistics & Monitoring
- **Daily Stats**: Real-time appointment and queue metrics
- **Wait Times**: Average wait time calculations
- **No-show Tracking**: Monitor appointment compliance
- **Service Analysis**: Track popular services

---

## 📊 API Response Features

### Pagination
All list endpoints support pagination:
```bash
?page=1&page_size=20
```

### Ordering
```bash
?ordering=appointment_date          # Ascending
?ordering=-appointment_date         # Descending
?ordering=appointment_date,appointment_time  # Multiple fields
```

### Filtering
Multiple filter combinations supported on all relevant fields.

---

## 🔒 Permissions

| Action | Required Permission |
|--------|-------------------|
| View Appointments | Any authenticated user |
| Create Appointment | Authenticated (usually receptionist) |
| Check-in Patient | Authenticated |
| Manage Queue | Authenticated |
| Call Patients | Authenticated (receptionist/nurse) |
| View Statistics | Authenticated |

---

## 💡 Integration Tips

### For Queue Display Screen
```javascript
// Poll every 30 seconds for current queue
setInterval(() => {
  fetch('http://localhost:8000/api/appointments/queue/current/', {
    headers: { 'Authorization': 'Token YOUR_TOKEN' }
  })
  .then(res => res.json())
  .then(data => updateQueueDisplay(data));
}, 30000);
```

### For Reception Dashboard
```javascript
// Get today's appointments and queue stats
Promise.all([
  fetch('/api/appointments/appointments/today/'),
  fetch('/api/appointments/queue/today_stats/')
]).then(responses => Promise.all(responses.map(r => r.json())))
  .then(([appointments, stats]) => {
    renderDashboard(appointments, stats);
  });
```

---

## 🚀 What's Next?

### Remaining API Modules:
1. **EMR API** (4-5 hours) - Visits, prescriptions, chronic monitoring
2. **Billing API** (3-4 hours) - Invoices, payments
3. **Inventory API** (3-4 hours) - Stock management
4. **Services API** (2-3 hours) - Medical exams, ultrasound, etc.
5. **Communications API** (2 hours) - SMS logging

**Total: ~14-18 hours to complete all APIs**

---

## 📖 Complete Endpoint List

### Appointments (12 endpoints)
- ✅ List, Create, Retrieve, Update, Delete
- ✅ Today's appointments
- ✅ Upcoming appointments
- ✅ Check-in
- ✅ Reschedule
- ✅ Statistics

### Queue (10 endpoints)
- ✅ List, Create, Retrieve, Update, Delete
- ✅ Current queue
- ✅ Call next patient
- ✅ Call specific patient
- ✅ Start service
- ✅ Complete service
- ✅ Today's stats

### Reminders (2 endpoints)
- ✅ List reminders
- ✅ Get reminder details

**Total New Endpoints: 24**
**Grand Total API Endpoints: 50+**

---

**Your Appointments & Queue API is production-ready! Test it in Swagger UI now! 🎉**

**Swagger UI:** http://localhost:8000/api/docs/
