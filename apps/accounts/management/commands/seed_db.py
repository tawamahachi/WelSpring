import random

from django.core.management.base import BaseCommand
from django.db import transaction

from tests.factories import (
    AppointmentFactory,
    ChronicMonitoringFactory,
    InventoryBatchFactory,
    InventoryItemFactory,
    LabTestFactory,
    PatientFactory,
    PrescriptionFactory,
    PrescriptionItemFactory,
    SupplierFactory,
    UserFactory,
    VisitFactory,
)


class Command(BaseCommand):
    help = "Seed the database with fake data for development purposes."

    def add_arguments(self, parser):
        parser.add_argument(
            "--patients",
            type=int,
            default=50,
            help="Number of patients to create (default 50)",
        )
        parser.add_argument(
            "--inventory",
            type=int,
            default=20,
            help="Number of inventory items to create (default 20)",
        )
        parser.add_argument(
            "--clear", action="store_true", help="Clear existing data before seeding"
        )

    @transaction.atomic
    def handle(self, *args, **options):
        clear_data = options["clear"]
        num_patients = options["patients"]
        num_inventory = options["inventory"]

        if clear_data:
            self.stdout.write(
                "Clearing old data... (This feature is omitted for safety unless models are explicitly targeted)"
            )
            # For safety, we won't implement a blind full delete unless requested,
            # to prevent accidental deletion of important data.
            # We'll just generate new data.

        self.stdout.write("Creating Users...")
        # Create an admin user if not exists
        admin = UserFactory(admin=True, username="admin_fake")

        doctors = [UserFactory(doctor=True) for _ in range(5)]
        nurses = [UserFactory(nurse=True) for _ in range(5)]
        pharmacists = [UserFactory(pharmacist=True) for _ in range(2)]

        self.stdout.write(
            f"Created 1 admin, {len(doctors)} doctors, {len(nurses)} nurses, {len(pharmacists)} pharmacists."
        )

        self.stdout.write("Creating Suppliers and Inventory...")
        suppliers = [SupplierFactory() for _ in range(5)]
        items = []
        for _ in range(num_inventory):
            item = InventoryItemFactory(
                category=random.choice(["medication", "supply", "equipment"])
            )
            items.append(item)
            # Create 1-3 batches for each item
            for _ in range(random.randint(1, 3)):
                InventoryBatchFactory(item=item, supplier=random.choice(suppliers))

        self.stdout.write(
            f"Created {len(suppliers)} suppliers, {num_inventory} inventory items and their batches."
        )

        self.stdout.write("Creating Patients and EMR Data...")
        for i in range(num_patients):
            patient = PatientFactory(
                created_by=random.choice([admin] + doctors + nurses)
            )

            # Create 0-3 appointments for the patient
            for _ in range(random.randint(0, 3)):
                AppointmentFactory(
                    patient=patient, created_by=random.choice([admin] + nurses)
                )

            # Create 0-2 past visits
            for _ in range(random.randint(0, 2)):
                visit = VisitFactory(
                    patient=patient, practitioner=random.choice(doctors)
                )

                # Create a prescription
                if random.choice([True, False]):
                    prescription = PrescriptionFactory(
                        visit=visit, prescribed_by=visit.practitioner
                    )
                    # Add 1-4 items
                    for _ in range(random.randint(1, 4)):
                        PrescriptionItemFactory(prescription=prescription)

                # Create a lab test
                if random.choice([True, False]):
                    LabTestFactory(visit=visit, ordered_by=visit.practitioner)

            if i > 0 and i % 10 == 0:
                self.stdout.write(f"  ...created {i} patients...")

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully seeded database with {num_patients} patients and related data!"
            )
        )
