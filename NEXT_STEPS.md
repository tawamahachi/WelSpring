# Next Steps - Getting Started Guide

## Quick Start (5 Minutes)

### 1. Create a Superuser Account
```bash
python manage.py createsuperuser
```
Follow the prompts to create an admin account.

### 2. Run the Development Server
```bash
python manage.py runserver
```

### 3. Access Django Admin
Open your browser: http://localhost:8000/admin
Login with your superuser credentials.

### 4. Explore the Database
You can now:
- Create test patients
- Add appointments
- Create visits
- Test billing
- Manage inventory

---

## Phase 1: Set Up Django Admin (Recommended First Step)

### Why Start Here?
- Immediate way to interact with your data
- Test all models without building UI
- Useful for debugging
- Can be used as interim solution

### Create Admin Files

For each app, create an `admin.py` file. Here's an example for **patients**:

**File: `apps/patients/admin.py`**
```python
from django.contrib import admin
from .models import Patient, PatientDocument, PatientNote


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ['patient_number', 'get_full_name', 'date_of_birth', 'phone_primary', 'is_chronic_patient', 'status']
    list_filter = ['status', 'is_chronic_patient', 'gender']
    search_fields = ['first_name', 'last_name', 'patient_number', 'phone_primary', 'national_id']
    readonly_fields = ['patient_number', 'created_at', 'updated_at']

    fieldsets = (
        ('Personal Information', {
            'fields': ('first_name', 'middle_name', 'last_name', 'date_of_birth', 'gender')
        }),
        ('Identification', {
            'fields': ('patient_number', 'national_id', 'passport_number')
        }),
        ('Contact', {
            'fields': ('phone_primary', 'phone_secondary', 'email', 'physical_address', 'city')
        }),
        ('Emergency Contact', {
            'fields': ('emergency_contact_name', 'emergency_contact_phone', 'emergency_contact_relationship')
        }),
        ('Medical Information', {
            'fields': ('blood_type', 'allergies', 'chronic_conditions', 'is_chronic_patient')
        }),
        ('Medical Aid', {
            'fields': ('medical_aid_provider', 'medical_aid_number', 'medical_aid_principal_member')
        }),
        ('Status', {
            'fields': ('status', 'general_notes')
        }),
        ('Metadata', {
            'fields': ('created_at', 'updated_at', 'created_by'),
            'classes': ('collapse',)
        }),
    )


@admin.register(PatientDocument)
class PatientDocumentAdmin(admin.ModelAdmin):
    list_display = ['title', 'patient', 'document_type', 'uploaded_at', 'uploaded_by']
    list_filter = ['document_type', 'uploaded_at']
    search_fields = ['title', 'patient__first_name', 'patient__last_name']


@admin.register(PatientNote)
class PatientNoteAdmin(admin.ModelAdmin):
    list_display = ['patient', 'is_alert', 'created_at', 'created_by']
    list_filter = ['is_alert', 'created_at']
    search_fields = ['note', 'patient__first_name', 'patient__last_name']
```

Repeat similar admin registrations for all apps!

---

## Phase 2: Build REST API

### Install Additional Packages (if not already done)
```bash
pip install djangorestframework django-filter drf-spectacular
```

### Create Serializers

**File: `apps/patients/serializers.py`**
```python
from rest_framework import serializers
from .models import Patient, PatientDocument, PatientNote


class PatientSerializer(serializers.ModelSerializer):
    age = serializers.SerializerMethodField()
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = Patient
        fields = '__all__'
        read_only_fields = ['patient_number', 'created_at', 'updated_at']

    def get_age(self, obj):
        return obj.get_age()

    def get_full_name(self, obj):
        return obj.get_full_name()


class PatientDocumentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientDocument
        fields = '__all__'
        read_only_fields = ['file_size', 'uploaded_at']


class PatientNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientNote
        fields = '__all__'
        read_only_fields = ['created_at', 'updated_at']
```

### Create ViewSets

**File: `apps/patients/views.py`**
```python
from rest_framework import viewsets, filters
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from .models import Patient, PatientDocument, PatientNote
from .serializers import PatientSerializer, PatientDocumentSerializer, PatientNoteSerializer


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.all()
    serializer_class = PatientSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ['status', 'is_chronic_patient', 'gender']
    search_fields = ['first_name', 'last_name', 'patient_number', 'phone_primary']
    ordering_fields = ['created_at', 'last_name', 'patient_number']
    ordering = ['-created_at']


class PatientDocumentViewSet(viewsets.ModelViewSet):
    queryset = PatientDocument.objects.all()
    serializer_class = PatientDocumentSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['patient', 'document_type']


class PatientNoteViewSet(viewsets.ModelViewSet):
    queryset = PatientNote.objects.all()
    serializer_class = PatientNoteSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend]
    filterset_fields = ['patient', 'is_alert']
```

### Create API URLs

**File: `apps/patients/urls.py`**
```python
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'patients', views.PatientViewSet)
router.register(r'documents', views.PatientDocumentViewSet)
router.register(r'notes', views.PatientNoteViewSet)

urlpatterns = [
    path('', include(router.urls)),
]
```

### Update Main URLs

**File: `welspring/urls.py`**
```python
from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('rest_framework.urls')),
    path('api/patients/', include('apps.patients.urls')),
    # Add more app URLs as you build them
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)
```

### Test the API
```bash
# Start server
python manage.py runserver

# Test endpoints (use Postman or curl)
curl http://localhost:8000/api/patients/patients/
```

---

## Phase 3: Africa's Talking SMS Integration

### 1. Sign Up for Africa's Talking
- Go to: https://africastalking.com/
- Create account
- Get API key from dashboard
- Start with sandbox mode (free)

### 2. Update .env File
```
AT_USERNAME=your_username
AT_API_KEY=your_api_key_here
AT_SENDER_ID=WELSPRING
SMS_ENABLED=True
```

### 3. Create SMS Service

**File: `apps/communications/services.py`**
```python
import africastalking
from django.conf import settings
from .models import SMSLog


class SMSService:
    def __init__(self):
        africastalking.initialize(
            username=settings.AT_USERNAME,
            api_key=settings.AT_API_KEY
        )
        self.sms = africastalking.SMS

    def send_sms(self, phone_number, message, message_type='general', patient=None):
        """Send SMS and log it"""
        try:
            # Create log entry
            sms_log = SMSLog.objects.create(
                recipient_phone=phone_number,
                patient=patient,
                message_type=message_type,
                message_content=message,
                status='pending'
            )

            # Send SMS
            response = self.sms.send(
                message,
                [phone_number],
                sender_id=settings.AT_SENDER_ID
            )

            # Update log
            if response['SMSMessageData']['Recipients']:
                recipient = response['SMSMessageData']['Recipients'][0]
                sms_log.mark_as_sent(recipient.get('messageId', ''))
                sms_log.cost = recipient.get('cost', 0)
                sms_log.save()

            return True, sms_log

        except Exception as e:
            if 'sms_log' in locals():
                sms_log.mark_as_failed(str(e))
            return False, str(e)

    def send_appointment_reminder(self, appointment):
        """Send appointment reminder SMS"""
        message = f"Reminder: You have an appointment at Wellspring Clinic on {appointment.appointment_date} at {appointment.appointment_time}. Call 0771234567 to reschedule."
        return self.send_sms(
            appointment.patient.phone_primary,
            message,
            'appointment_reminder',
            appointment.patient
        )
```

---

## Phase 4: Frontend Development

### Option A: Django Templates (Recommended for Speed)

**Pros:**
- Faster development
- Server-rendered (works without JS)
- Simpler deployment
- Good for Zimbabwe (slower internet)

**Cons:**
- Less interactive
- Not as modern feel

### Option B: React + TypeScript

**Pros:**
- Modern, interactive UI
- Better user experience
- Reusable components
- Good for mobile

**Cons:**
- Slower development
- Requires separate deployment
- More complex

### Quick Start with Django Templates

1. Create templates directory structure
2. Add Bootstrap/Tailwind CSS
3. Create base template
4. Build views for each page

---

## Phase 5: Celery for Background Tasks

### 1. Install Redis (Required for Celery)
- Windows: Download from https://github.com/microsoftarchive/redis/releases
- Or use Docker: `docker run -d -p 6379:6379 redis`

### 2. Create Celery Tasks

**File: `apps/communications/tasks.py`**
```python
from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from apps.appointments.models import Appointment
from .services import SMSService


@shared_task
def send_appointment_reminders():
    """Send reminders for tomorrow's appointments"""
    tomorrow = timezone.now().date() + timedelta(days=1)
    appointments = Appointment.objects.filter(
        appointment_date=tomorrow,
        status='scheduled',
        reminder_sent_at__isnull=True
    )

    sms_service = SMSService()
    for appointment in appointments:
        success, _ = sms_service.send_appointment_reminder(appointment)
        if success:
            appointment.reminder_sent_at = timezone.now()
            appointment.save()
```

### 3. Start Celery Worker
```bash
celery -A welspring worker -l info
celery -A welspring beat -l info  # For scheduled tasks
```

---

## Development Workflow Recommendation

### Week-by-Week Plan

**Week 1: Admin & API Foundation**
- Day 1-2: Django admin for all models
- Day 3-5: Core API endpoints (Patients, Appointments)
- Day 6-7: Test and document APIs

**Week 2: More APIs & SMS**
- Day 1-3: EMR, Billing, Inventory APIs
- Day 4-5: Africa's Talking integration
- Day 6-7: Test SMS sending

**Week 3: Frontend Start**
- Day 1-2: Choose frontend approach & set up
- Day 3-7: Build patient registration & search UI

**Week 4: More Frontend**
- Day 1-3: Appointment scheduling UI
- Day 4-5: Queue management display
- Day 6-7: EMR consultation form

**Week 5-6: Continue Frontend**
- Billing interface
- Inventory management
- Reports

**Week 7: Integration & Testing**
- End-to-end workflow testing
- Bug fixes
- Performance optimization

**Week 8: Deployment & Training**
- Production setup
- Data migration
- User training
- Go-live

---

## Tools You'll Need

### Development
- **VS Code** (or your preferred IDE)
- **Postman** (for API testing)
- **Git** (version control)
- **PostgreSQL** (for production)
- **Redis** (for Celery)

### Testing
- **pytest** (Python testing)
- **Factory Boy** (test data generation)

### Deployment
- **Docker** (optional, for containerization)
- **Gunicorn** (production server)
- **Nginx** (reverse proxy)

---

## Resources

### Documentation
- Django: https://docs.djangoproject.com/
- DRF: https://www.django-rest-framework.org/
- Africa's Talking: https://africastalking.com/docs
- Paynow: https://developers.paynow.co.zw/

### Learning
- Django REST Framework tutorial
- React tutorial (if choosing React)
- Tailwind CSS docs

---

## Getting Help

If you get stuck:
1. Check Django/DRF documentation
2. Search Stack Overflow
3. Check project's PROGRESS.md file
4. Review the models - they have helpful comments

---

## Final Tips

1. **Start Small**: Don't try to build everything at once
2. **Test Early**: Test each feature as you build it
3. **Commit Often**: Use git to save your progress
4. **Document**: Write README for each module you complete
5. **Ask Questions**: If unsure, plan first before coding

**You've got a solid foundation. Now build on it step by step! 🚀**
