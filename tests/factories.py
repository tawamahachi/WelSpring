"""
Factory Boy factories for WelSpring test suite.
Provides reusable test data generators for all major models.
"""
import factory
from factory.django import DjangoModelFactory
from django.utils import timezone
from decimal import Decimal
import uuid


class UserFactory(DjangoModelFactory):
    """Factory for creating User instances."""

    class Meta:
        model = "accounts.User"
        django_get_or_create = ("username",)

    user_id = factory.LazyFunction(uuid.uuid4)
    username = factory.Sequence(lambda n: f"user_{n}")
    email = factory.LazyAttribute(lambda o: f"{o.username}@welspring.test")
    full_name = factory.Faker("name")
    phone = factory.Faker("phone_number")
    role = "doctor"
    is_active = True
    is_staff = True
    password = factory.PostGenerationMethodCall("set_password", "TestPass123!")
    password_changed_at = factory.LazyFunction(timezone.now)

    class Params:
        admin = factory.Trait(role="admin", is_superuser=True)
        doctor = factory.Trait(role="doctor")
        nurse = factory.Trait(role="nurse")
        receptionist = factory.Trait(role="receptionist")
        pharmacist = factory.Trait(role="pharmacist")


class PatientFactory(DjangoModelFactory):
    """Factory for creating Patient instances."""

    class Meta:
        model = "patients.Patient"

    patient_id = factory.LazyFunction(uuid.uuid4)
    first_name = factory.Faker("first_name")
    last_name = factory.Faker("last_name")
    date_of_birth = factory.Faker("date_of_birth", minimum_age=1, maximum_age=90)
    gender = factory.Iterator(["M", "F"])
    phone_primary = "+263771234567"
    physical_address = factory.Faker("address")
    city = "Harare"
    emergency_contact_name = factory.Faker("name")
    emergency_contact_phone = "+263771234568"
    status = "active"
    created_by = factory.SubFactory(UserFactory)


class AppointmentFactory(DjangoModelFactory):
    """Factory for creating Appointment instances."""

    class Meta:
        model = "appointments.Appointment"

    patient = factory.SubFactory(PatientFactory)
    appointment_date = factory.LazyFunction(lambda: timezone.now().date())
    appointment_time = factory.LazyFunction(lambda: timezone.now().time())
    appointment_type = "consultation"
    status = "scheduled"
    created_by = factory.SubFactory(UserFactory)


class VisitFactory(DjangoModelFactory):
    """Factory for creating Visit instances."""

    class Meta:
        model = "emr.Visit"

    visit_id = factory.LazyFunction(uuid.uuid4)
    patient = factory.SubFactory(PatientFactory)
    visit_date = factory.LazyFunction(lambda: timezone.now().date())
    visit_time = factory.LazyFunction(lambda: timezone.now().time())
    visit_type = "consultation"
    practitioner = factory.SubFactory(UserFactory, doctor=True)
    chief_complaint = factory.Faker("sentence")
    diagnosis = factory.Faker("sentence")
    status = "in_progress"


class PrescriptionFactory(DjangoModelFactory):
    """Factory for creating Prescription instances."""

    class Meta:
        model = "emr.Prescription"

    prescription_id = factory.LazyFunction(uuid.uuid4)
    visit = factory.SubFactory(VisitFactory)
    patient = factory.LazyAttribute(lambda o: o.visit.patient)
    prescribed_by = factory.SubFactory(UserFactory, doctor=True)
    status = "pending"


class PrescriptionItemFactory(DjangoModelFactory):
    """Factory for creating PrescriptionItem instances."""

    class Meta:
        model = "emr.PrescriptionItem"

    prescription = factory.SubFactory(PrescriptionFactory)
    medication_name = factory.Faker("word")
    dosage = "500mg"
    frequency = "twice daily"
    duration = "7 days"
    quantity_prescribed = 14
    quantity_dispensed = 0
    instructions = "Take after meals"


class ChronicMonitoringFactory(DjangoModelFactory):
    """Factory for creating ChronicMonitoring instances."""

    class Meta:
        model = "emr.ChronicMonitoring"

    monitoring_id = factory.LazyFunction(uuid.uuid4)
    patient = factory.SubFactory(PatientFactory)
    visit = factory.SubFactory(VisitFactory)
    condition_type = "hypertension"
    bp_systolic = 130
    bp_diastolic = 85


class LabTestFactory(DjangoModelFactory):
    """Factory for creating LabTest instances."""

    class Meta:
        model = "emr.LabTest"

    test_id = factory.LazyFunction(uuid.uuid4)
    visit = factory.SubFactory(VisitFactory)
    patient = factory.LazyAttribute(lambda o: o.visit.patient)
    ordered_by = factory.SubFactory(UserFactory, doctor=True)
    test_type = "blood_count"
    status = "ordered"


class SupplierFactory(DjangoModelFactory):
    """Factory for creating Supplier instances."""

    class Meta:
        model = "inventory.Supplier"

    supplier_id = factory.LazyFunction(uuid.uuid4)
    supplier_name = factory.Faker("company")
    phone = "+263771234569"
    is_active = True


class InventoryItemFactory(DjangoModelFactory):
    """Factory for creating InventoryItem instances."""

    class Meta:
        model = "inventory.InventoryItem"

    item_id = factory.LazyFunction(uuid.uuid4)
    item_code = factory.Sequence(lambda n: f"MED-{n:04d}")
    item_name = factory.Faker("word")
    category = "medication"
    unit_of_measure = "tablets"
    current_stock = 100
    minimum_stock_level = 10
    reorder_point = 20
    reorder_quantity = 100
    unit_cost = Decimal("5.00")
    selling_price = Decimal("10.00")
    is_active = True


class InventoryBatchFactory(DjangoModelFactory):
    """Factory for creating InventoryBatch instances."""

    class Meta:
        model = "inventory.InventoryBatch"

    batch_id = factory.LazyFunction(uuid.uuid4)
    item = factory.SubFactory(InventoryItemFactory)
    batch_number = factory.Sequence(lambda n: f"BATCH-{n:04d}")
    quantity = 100
    expiry_date = factory.LazyFunction(
        lambda: (timezone.now() + timezone.timedelta(days=365)).date()
    )
    supplier = factory.SubFactory(SupplierFactory)
    unit_cost = Decimal("5.00")
    status = "active"
