"""
Django management command to generate synthetic test data for all modules
Usage: python manage.py generate_test_data
"""

import random
from datetime import datetime, timedelta
from decimal import Decimal

from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import User
from apps.appointments.models import Appointment
from apps.billing.models import Bill, BillItem, Payment
from apps.emr.models import LabTest, Prescription, Visit
from apps.inventory.models import (
    InventoryItem,
    PurchaseOrder,
    PurchaseOrderItem,
    Supplier,
)
from apps.patients.models import Patient
from apps.services.models import (
    FamilyPlanning,
    MedicalExamination,
    UltrasoundScan,
    WoundCare,
)


class Command(BaseCommand):
    help = "Generate synthetic test data for all modules"

    def add_arguments(self, parser):
        parser.add_argument(
            "--patients",
            type=int,
            default=50,
            help="Number of patients to create (default: 50)",
        )
        parser.add_argument(
            "--clear",
            action="store_true",
            help="Clear existing data before generating new data",
        )

    def handle(self, *args, **options):
        num_patients = options["patients"]
        clear_data = options["clear"]

        if clear_data:
            self.stdout.write(self.style.WARNING("Clearing existing data..."))
            self.clear_data()

        self.stdout.write(self.style.SUCCESS("Starting data generation..."))

        # Create users
        users = self.create_users()
        self.stdout.write(self.style.SUCCESS(f"Created {len(users)} users"))

        # Create patients
        patients = self.create_patients(num_patients)
        self.stdout.write(self.style.SUCCESS(f"Created {len(patients)} patients"))

        # Create appointments
        appointments = self.create_appointments(patients, users)
        self.stdout.write(
            self.style.SUCCESS(f"Created {len(appointments)} appointments")
        )

        # Create EMR visits
        visits = self.create_visits(patients, users, appointments)
        self.stdout.write(self.style.SUCCESS(f"Created {len(visits)} visits"))

        # Create bills and payments
        bills = self.create_bills(patients, users, visits)
        self.stdout.write(self.style.SUCCESS(f"Created {len(bills)} bills"))

        payments = self.create_payments(bills)
        self.stdout.write(self.style.SUCCESS(f"Created {len(payments)} payments"))

        # Create inventory data
        suppliers, items, purchase_orders = self.create_inventory_data(users)
        self.stdout.write(
            self.style.SUCCESS(
                f"Created {len(suppliers)} suppliers, {len(items)} inventory items, {len(purchase_orders)} purchase orders"
            )
        )

        # Create service records
        services = self.create_service_records(patients, users, visits)
        self.stdout.write(self.style.SUCCESS(f"Created {services} service records"))

        self.stdout.write(self.style.SUCCESS("\n=== Data Generation Complete ==="))
        self.stdout.write(f"Patients: {len(patients)}")
        self.stdout.write(f"Appointments: {len(appointments)}")
        self.stdout.write(f"Visits: {len(visits)}")
        self.stdout.write(f"Bills: {len(bills)}")
        self.stdout.write(f"Payments: {len(payments)}")
        self.stdout.write(f"Inventory Items: {len(items)}")
        self.stdout.write(f"Service Records: {services}")
        self.stdout.write(self.style.SUCCESS("=================================\n"))

    def clear_data(self):
        """Clear existing test data (preserves admin user)"""
        Payment.objects.all().delete()
        BillItem.objects.all().delete()
        Bill.objects.all().delete()
        PurchaseOrderItem.objects.all().delete()
        PurchaseOrder.objects.all().delete()
        InventoryItem.objects.all().delete()
        Supplier.objects.all().delete()
        LabTest.objects.all().delete()
        Prescription.objects.all().delete()
        MedicalExamination.objects.all().delete()
        UltrasoundScan.objects.all().delete()
        WoundCare.objects.all().delete()
        FamilyPlanning.objects.all().delete()
        Visit.objects.all().delete()
        Appointment.objects.all().delete()
        Patient.objects.all().delete()
        User.objects.exclude(username="admin").delete()

    def create_users(self):
        """Create staff users"""
        new_users = []

        # Create doctors
        doctor_names = ["Dr. James Smith", "Dr. Sarah Johnson", "Dr. Michael Brown"]
        for name in doctor_names:
            if not User.objects.filter(full_name=name).exists():
                user = User.objects.create(
                    username=name.lower().replace(" ", "_").replace(".", ""),
                    full_name=name,
                    email=f"{name.lower().replace(' ', '.').replace('.', '')}@wellspring.com",
                    password=make_password("password123"),
                    role="doctor",
                    is_active=True,
                )
                new_users.append(user)

        # Create nurses
        nurse_names = ["Nurse Mary Wilson", "Nurse John Davis"]
        for name in nurse_names:
            if not User.objects.filter(full_name=name).exists():
                user = User.objects.create(
                    username=name.lower().replace(" ", "_"),
                    full_name=name,
                    email=f"{name.lower().replace(' ', '.')}@wellspring.com",
                    password=make_password("password123"),
                    role="nurse",
                    is_active=True,
                )
                new_users.append(user)

        # Create receptionist
        if not User.objects.filter(full_name="Jane Anderson").exists():
            user = User.objects.create(
                username="jane_anderson",
                full_name="Jane Anderson",
                email="jane.anderson@wellspring.com",
                password=make_password("password123"),
                role="receptionist",
                is_active=True,
            )
            new_users.append(user)

        # Create pharmacist
        if not User.objects.filter(full_name="Robert Taylor").exists():
            user = User.objects.create(
                username="robert_taylor",
                full_name="Robert Taylor",
                email="robert.taylor@wellspring.com",
                password=make_password("password123"),
                role="pharmacist",
                is_active=True,
            )
            new_users.append(user)

        # Return all staff users (both new and existing)
        all_users = list(
            User.objects.filter(
                role__in=["doctor", "nurse", "receptionist", "pharmacist"]
            )
        )
        return all_users

    def create_patients(self, count):
        """Create random patients"""
        patients = []
        first_names = [
            "John",
            "Mary",
            "James",
            "Patricia",
            "Robert",
            "Jennifer",
            "Michael",
            "Linda",
            "William",
            "Elizabeth",
            "David",
            "Barbara",
            "Richard",
            "Susan",
            "Joseph",
            "Jessica",
        ]
        last_names = [
            "Smith",
            "Johnson",
            "Williams",
            "Brown",
            "Jones",
            "Garcia",
            "Miller",
            "Davis",
            "Rodriguez",
            "Martinez",
            "Hernandez",
            "Lopez",
            "Gonzalez",
            "Wilson",
            "Anderson",
            "Thomas",
        ]
        genders = ["male", "female"]
        blood_types = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]

        for _ in range(count):
            gender = random.choice(genders)
            first_name = random.choice(first_names)
            last_name = random.choice(last_names)

            # Generate birth date (18-80 years old)
            age_days = random.randint(18 * 365, 80 * 365)
            birth_date = timezone.now().date() - timedelta(days=age_days)

            patient = Patient.objects.create(
                first_name=first_name,
                last_name=last_name,
                date_of_birth=birth_date,
                gender="M" if gender == "male" else "F",
                phone_primary=f"+263{random.randint(700000000, 799999999)}",
                email=f"{first_name.lower()}.{last_name.lower()}@email.com",
                physical_address=f"{random.randint(100, 9999)} {random.choice(['Main', 'Oak', 'Maple', 'Cedar', 'Elm'])} St, {random.choice(['Harare', 'Bulawayo', 'Gweru', 'Mutare'])}",
                city=random.choice(["Harare", "Bulawayo", "Gweru", "Mutare"]),
                blood_type=random.choice(blood_types),
                allergies=(
                    random.choice(["None", "Penicillin", "Peanuts", "Latex"])
                    if random.random() > 0.5
                    else ""
                ),
                emergency_contact_name=f"{random.choice(first_names)} {random.choice(last_names)}",
                emergency_contact_phone=f"+263{random.randint(700000000, 799999999)}",
            )
            patients.append(patient)

        return patients

    def create_appointments(self, patients, users):
        """Create appointments"""
        appointments = []
        doctors = [u for u in users if u.role == "doctor"]

        # Create appointments for the past month and next month
        for _ in range(len(patients) * 2):  # 2 appointments per patient on average
            patient = random.choice(patients)
            doctor = random.choice(doctors)

            # Random date within past month or next month
            days_offset = random.randint(-30, 30)
            appointment_date = timezone.now().date() + timedelta(days=days_offset)

            # Random time during work hours
            hour = random.randint(8, 16)
            minute = random.choice([0, 15, 30, 45])
            appointment_time = f"{hour:02d}:{minute:02d}"

            # Determine status based on date
            if days_offset < -1:
                status = random.choice(
                    ["completed", "completed", "completed", "cancelled"]
                )
            elif days_offset == 0:
                status = random.choice(["checked_in", "in_progress"])
            else:
                status = random.choice(["scheduled", "confirmed"])

            appointment = Appointment.objects.create(
                patient=patient,
                practitioner=doctor,
                appointment_date=appointment_date,
                appointment_time=appointment_time,
                service_type=random.choice(
                    ["consultation", "chronic_care", "wound_care"]
                ),
                notes=random.choice(
                    [
                        "Check-up",
                        "Follow-up",
                        "Consultation",
                        "Sick visit",
                        "Annual physical",
                    ]
                ),
                status=status,
            )
            appointments.append(appointment)

        return appointments

    def create_visits(self, patients, users, appointments):
        """Create EMR visits"""
        visits = []
        doctors = [u for u in users if u.role == "doctor"]

        # Create visits from completed appointments
        completed_appointments = [a for a in appointments if a.status == "completed"]

        for appointment in completed_appointments[
            : int(len(completed_appointments) * 0.8)
        ]:  # 80% have visits
            # Prepare vital signs as JSON
            vital_signs = {
                "temperature": round(random.uniform(36.0, 37.5), 1),
                "pulse": random.randint(60, 100),
                "blood_pressure": f"{random.randint(110, 140)}/{random.randint(70, 90)}",
                "respiratory_rate": random.randint(12, 20),
                "weight": round(random.uniform(50, 100), 1),
                "height": round(random.uniform(150, 190), 1),
            }

            chief_complaint = (
                appointment.notes if appointment.notes else "General consultation"
            )

            visit = Visit.objects.create(
                patient=appointment.patient,
                practitioner=appointment.practitioner,
                visit_date=appointment.appointment_date,
                visit_time=appointment.appointment_time,
                visit_type=random.choice(["consultation", "chronic_care"]),
                chief_complaint=chief_complaint,
                history_present_illness=f"Patient presents with {chief_complaint.lower()}",
                physical_examination="Within normal limits",
                diagnosis=random.choice(
                    [
                        "Upper respiratory infection",
                        "Hypertension",
                        "Diabetes Type 2",
                        "Headache",
                        "Back pain",
                        "Allergic rhinitis",
                    ]
                ),
                assessment_plan="Continue current medications, follow up in 2 weeks",
                vital_signs=vital_signs,
                status="completed",
            )
            visits.append(visit)

            # Add prescriptions (random chance)
            if random.random() > 0.5:
                prescription = Prescription.objects.create(
                    visit=visit,
                    patient=visit.patient,
                    prescribed_by=visit.practitioner,
                    status="pending",
                )
                # Note: PrescriptionItem would be created here but skipping for simplicity

        return visits

    def create_bills(self, patients, users, visits):
        """Create bills"""
        bills = []

        for visit in visits[: int(len(visits) * 0.7)]:  # 70% of visits have bills
            subtotal = Decimal(str(random.uniform(50, 200)))
            bill = Bill.objects.create(
                patient=visit.patient,
                visit=visit,
                bill_date=visit.visit_date,
                subtotal=subtotal,
                tax_amount=Decimal("0.00"),
                discount_amount=Decimal("0.00"),
            )
            bills.append(bill)

        return bills

    def create_payments(self, bills):
        """Create payments for bills"""
        payments = []

        for bill in bills:
            # 60% of bills get at least one payment
            if random.random() < 0.6:
                # Partial or full payment
                if random.random() < 0.7:  # 70% pay in full
                    payment_amount = bill.total_amount
                else:  # 30% make partial payment
                    payment_amount = bill.total_amount * Decimal(
                        str(random.uniform(0.3, 0.9))
                    )

                payment = Payment.objects.create(
                    bill=bill,
                    patient=bill.patient,
                    amount=payment_amount,
                    payment_method=random.choice(
                        ["cash", "mobile_money", "bank_card", "bank_transfer"]
                    ),
                    transaction_status="successful",
                    payment_date=bill.bill_date,
                    payment_time=timezone.now().time(),
                    reference_number=f"PAY{random.randint(10000, 99999)}",
                    notes="Test payment data",
                )
                payments.append(payment)

                # Update bill status based on payment
                bill.amount_paid = payment_amount
                bill.amount_outstanding = bill.total_amount - payment_amount
                if bill.amount_outstanding <= 0:
                    bill.status = "paid"
                elif bill.amount_paid > 0:
                    bill.status = "partial"
                bill.save()

        return payments

    def create_inventory_data(self, users):
        """Create inventory data"""
        # Create suppliers
        suppliers = []
        supplier_names = [
            "MedSupply Inc",
            "PharmaCorp",
            "HealthMed Distributors",
            "MedEquip Solutions",
        ]
        for name in supplier_names:
            supplier = Supplier.objects.create(
                supplier_name=name,
                contact_person=f"Sales Manager - {name}",
                phone=f"+1{random.randint(2000000000, 9999999999)}",
                email=f"sales@{name.lower().replace(' ', '')}.com",
                physical_address=f"{random.randint(100, 999)} Business Pkwy",
                is_active=True,
            )
            suppliers.append(supplier)

        # Create inventory items
        items = []
        medications = [
            ("Paracetamol 500mg", "MED-001"),
            ("Amoxicillin 250mg", "MED-002"),
            ("Ibuprofen 200mg", "MED-003"),
            ("Metformin 500mg", "MED-004"),
            ("Lisinopril 10mg", "MED-005"),
        ]
        supplies = [
            ("Syringes 10ml", "SUP-001"),
            ("Bandages", "SUP-002"),
            ("Surgical Gloves", "SUP-003"),
            ("Cotton Swabs", "SUP-004"),
            ("Alcohol Swabs", "SUP-005"),
        ]

        for name, code in medications + supplies:
            category = "medication" if code.startswith("MED") else "supplies"
            item = InventoryItem.objects.create(
                item_code=code,
                item_name=name,
                category=category,
                unit_of_measure="Box" if category == "medication" else "Pack",
                current_stock=random.randint(20, 200),
                minimum_stock_level=10,
                reorder_point=15,
                unit_cost=Decimal(str(random.uniform(5, 50))),
                preferred_supplier=random.choice(suppliers),
                is_active=True,
            )
            items.append(item)

        # Create purchase orders
        purchase_orders = []
        pharmacists = [u for u in users if u.role == "pharmacist"]
        if pharmacists:
            for _ in range(10):
                po = PurchaseOrder.objects.create(
                    supplier=random.choice(suppliers),
                    expected_delivery_date=timezone.now().date()
                    + timedelta(days=random.randint(7, 30)),
                    status=random.choice(["draft", "sent", "confirmed", "received"]),
                    created_by=random.choice(pharmacists),
                )

                # Add items to PO
                for _ in range(random.randint(2, 5)):
                    item = random.choice(items)
                    quantity = random.randint(10, 100)
                    unit_cost = item.unit_cost

                    PurchaseOrderItem.objects.create(
                        purchase_order=po,
                        item=item,
                        quantity_ordered=quantity,
                        unit_cost=unit_cost,
                        total_cost=quantity * unit_cost,
                    )

                purchase_orders.append(po)

        return suppliers, items, purchase_orders

    def create_service_records(self, patients, users, visits):
        """Create service records"""
        doctors = [u for u in users if u.role == "doctor"]

        # Medical examinations
        for i in range(20):
            patient = random.choice(patients)
            visit = random.choice(visits)
            MedicalExamination.objects.create(
                visit=visit,
                patient=patient,
                exam_type=random.choice(
                    [
                        "pre_employment",
                        "driver_license",
                        "study_permit",
                        "fitness_certificate",
                    ]
                ),
                requesting_organization=random.choice(
                    ["ABC Company", "DMV", "University", "Sports Club"]
                ),
                examiner=random.choice(doctors),
                certificate_number=f"CERT{timezone.now().year}{str(i+1).zfill(5)}",
                general_appearance="Well nourished, no distress",
                cardiovascular="Normal heart sounds",
                respiratory="Clear breath sounds",
                blood_pressure=f"{random.randint(110, 130)}/{random.randint(70, 85)}",
                pulse=random.randint(60, 80),
                fit_for_purpose=True,
            )

        # Ultrasound scans
        female_patients = [p for p in patients if p.gender == "F"]
        for _ in range(15):
            patient = random.choice(
                female_patients
                if female_patients and random.random() > 0.3
                else patients
            )
            visit = random.choice(visits)
            scan_type = random.choice(
                ["obstetric", "abdominal", "pelvic", "breast", "thyroid"]
            )

            UltrasoundScan.objects.create(
                visit=visit,
                patient=patient,
                scan_type=scan_type,
                gestational_age_weeks=(
                    random.randint(8, 38) if scan_type == "obstetric" else None
                ),
                gestational_age_days=(
                    random.randint(0, 6) if scan_type == "obstetric" else None
                ),
                indication=(
                    "Routine scan" if scan_type == "obstetric" else "Abdominal pain"
                ),
                findings="No abnormalities detected",
                impression="Normal findings",
                performed_by=random.choice(doctors),
            )

        # Wound care records
        for _ in range(10):
            patient = random.choice(patients)
            visit = random.choice(visits)
            WoundCare.objects.create(
                visit=visit,
                patient=patient,
                wound_date=timezone.now().date()
                - timedelta(days=random.randint(1, 30)),
                wound_location=random.choice(
                    ["Left leg", "Right arm", "Abdomen", "Back", "Foot"]
                ),
                wound_type=random.choice(["surgical", "traumatic", "ulcer", "burn"]),
                wound_size_length=Decimal(str(random.uniform(1, 10))),
                wound_size_width=Decimal(str(random.uniform(1, 8))),
                wound_appearance="Clean wound bed, granulation tissue present",
                treatment_performed="Cleaned with saline, applied dressing",
                dressing_type="Hydrocolloid dressing",
                healing_status=random.choice(["improving", "no_change", "healed"]),
                performed_by=random.choice(doctors),
            )

        # Family planning records
        for _ in range(15):
            patient = random.choice(female_patients)
            visit = random.choice(visits)
            FamilyPlanning.objects.create(
                visit=visit,
                patient=patient,
                method=random.choice(["pills", "injection", "implant", "iud"]),
                method_start_date=timezone.now().date()
                - timedelta(days=random.randint(30, 365)),
                next_appointment_date=timezone.now().date()
                + timedelta(days=random.randint(30, 90)),
                counseling_provided="Discussed method, side effects, and effectiveness",
                side_effects_discussed=True,
                blood_pressure=f"{random.randint(110, 130)}/{random.randint(70, 85)}",
                weight=Decimal(str(random.uniform(50, 80))),
                performed_by=random.choice(doctors),
            )

        return 20 + 15 + 10 + 15  # Total service records created
