import random
from datetime import timedelta
from decimal import Decimal

from faker import Faker

from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import User
from apps.emr.models import Visit
from apps.patients.models import Patient
from apps.services.models import (
    FamilyPlanning,
    MedicalExamination,
    UltrasoundScan,
    WoundCare,
)


class Command(BaseCommand):
    help = "Generate fake service data using Faker, focused on current month"

    def handle(self, *args, **kwargs):
        fake = Faker()
        today = timezone.now().date()
        start_of_month = today.replace(day=1)

        patients = list(Patient.objects.all())
        doctors = list(User.objects.filter(role="doctor"))
        visits = list(Visit.objects.all())

        if not patients or not doctors or not visits:
            self.stdout.write(
                self.style.ERROR(
                    "Need existing patients, doctors, and visits to attach service records."
                )
            )
            return

        female_patients = [p for p in patients if p.gender == "F"]

        self.stdout.write("Generating Medical Examinations...")
        for _ in range(30):
            patient = random.choice(patients)
            visit = random.choice(visits)
            exam_date = fake.date_between(start_date=start_of_month, end_date=today)

            exam = MedicalExamination.objects.create(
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
                requesting_organization=fake.company(),
                examiner=random.choice(doctors),
                general_appearance=fake.sentence(),
                cardiovascular=fake.sentence(),
                respiratory=fake.sentence(),
                blood_pressure=f"{random.randint(110, 130)}/{random.randint(70, 85)}",
                pulse=random.randint(60, 80),
                fit_for_purpose=random.choice([True, True, True, False]),
                certificate_generated=True,
                certificate_number=f"CERT-FAKE-{random.randint(100000, 999999)}",
            )
            MedicalExamination.objects.filter(pk=exam.pk).update(exam_date=exam_date)
            if exam.fit_for_purpose and random.random() < 0.2:
                MedicalExamination.objects.filter(pk=exam.pk).update(
                    restrictions="Must wear corrective lenses"
                )

        self.stdout.write("Generating Ultrasound Scans...")
        for _ in range(30):
            scan_type = random.choice(
                ["obstetric", "abdominal", "pelvic", "breast", "thyroid"]
            )
            is_obstetric = scan_type == "obstetric"
            valid_patients = female_patients if is_obstetric else patients
            if not valid_patients:
                continue

            scan = UltrasoundScan.objects.create(
                visit=random.choice(visits),
                patient=random.choice(valid_patients),
                scan_type=scan_type,
                gestational_age_weeks=random.randint(8, 38) if is_obstetric else None,
                gestational_age_days=random.randint(0, 6) if is_obstetric else None,
                indication=fake.sentence(),
                findings=fake.text(),
                impression=fake.sentence(),
                performed_by=random.choice(doctors),
            )
            scan_date = fake.date_between(start_date=start_of_month, end_date=today)
            UltrasoundScan.objects.filter(pk=scan.pk).update(scan_date=scan_date)

        self.stdout.write("Generating Wound Care...")
        for _ in range(30):
            wound = WoundCare.objects.create(
                visit=random.choice(visits),
                patient=random.choice(patients),
                wound_date=fake.date_between(
                    start_date=start_of_month - timedelta(days=30), end_date=today
                ),
                wound_location=random.choice(
                    ["Left leg", "Right arm", "Abdomen", "Back", "Foot"]
                ),
                wound_type=random.choice(["surgical", "traumatic", "ulcer", "burn"]),
                wound_size_length=Decimal(str(round(random.uniform(1, 10), 1))),
                wound_size_width=Decimal(str(round(random.uniform(1, 8), 1))),
                wound_appearance=fake.sentence(),
                treatment_performed=fake.sentence(),
                dressing_type=fake.word(),
                healing_status=random.choice(
                    ["improving", "no_change", "healed", "deteriorating"]
                ),
                performed_by=random.choice(doctors),
            )
            assessment_date = fake.date_between(
                start_date=start_of_month, end_date=today
            )
            WoundCare.objects.filter(pk=wound.pk).update(
                assessment_date=assessment_date
            )

        self.stdout.write("Generating Family Planning...")
        for _ in range(30):
            if not female_patients:
                break
            fp = FamilyPlanning.objects.create(
                visit=random.choice(visits),
                patient=random.choice(female_patients),
                method=random.choice(
                    ["pills", "injection", "implant", "iud", "condoms"]
                ),
                method_start_date=fake.date_between(
                    start_date=start_of_month - timedelta(days=365), end_date=today
                ),
                next_appointment_date=fake.date_between(
                    start_date=today, end_date=today + timedelta(days=90)
                ),
                counseling_provided=fake.sentence(),
                side_effects_discussed=True,
                blood_pressure=f"{random.randint(110, 130)}/{random.randint(70, 85)}",
                weight=Decimal(str(round(random.uniform(50, 80), 1))),
                performed_by=random.choice(doctors),
            )
            visit_date = fake.date_between(start_date=start_of_month, end_date=today)
            FamilyPlanning.objects.filter(pk=fp.pk).update(visit_date=visit_date)

        self.stdout.write(
            self.style.SUCCESS(
                "Successfully generated fake service data for this month!"
            )
        )
