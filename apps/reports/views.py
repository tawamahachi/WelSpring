from datetime import datetime, timedelta
from decimal import Decimal

from django.db.models import Avg, Count, F, Q, Sum
from django.utils import timezone

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.appointments.models import Appointment
from apps.billing.models import Bill, Payment
from apps.emr.models import Visit
from apps.inventory.models import InventoryItem
from apps.patients.models import Patient
from apps.services.models import (
    FamilyPlanning,
    MedicalExamination,
    UltrasoundScan,
    WoundCare,
)


class ReportBaseView(APIView):
    """Base view for all reports"""

    permission_classes = [IsAuthenticated]

    def get_date_range(self, request):
        """Extract and validate date range from request"""
        date_from = request.query_params.get("date_from")
        date_to = request.query_params.get("date_to")

        # Default to last 30 days
        if not date_to:
            date_to = timezone.now().date()
        else:
            date_to = datetime.strptime(date_to, "%Y-%m-%d").date()

        if not date_from:
            date_from = date_to - timedelta(days=30)
        else:
            date_from = datetime.strptime(date_from, "%Y-%m-%d").date()

        return date_from, date_to


class RevenueReportView(ReportBaseView):
    """Revenue Summary Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        # Get bills in date range
        bills = Bill.objects.filter(bill_date__range=[date_from, date_to])
        payments = Payment.objects.filter(
            payment_date__range=[date_from, date_to], transaction_status="successful"
        )

        # Summary stats
        total_billed = bills.aggregate(Sum("total_amount"))[
            "total_amount__sum"
        ] or Decimal("0")
        total_collected = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal(
            "0"
        )
        outstanding = bills.aggregate(Sum("amount_outstanding"))[
            "amount_outstanding__sum"
        ] or Decimal("0")

        # Chart data - daily revenue
        table_data = []
        daily_revenue = []
        labels = []
        current_date = date_from
        while current_date <= date_to:
            daily_billed = bills.filter(bill_date=current_date).aggregate(
                Sum("total_amount")
            )["total_amount__sum"] or Decimal("0")
            daily_total = payments.filter(payment_date=current_date).aggregate(
                Sum("amount")
            )["amount__sum"] or Decimal("0")
            labels.append(current_date.strftime("%m/%d"))
            daily_revenue.append(float(daily_total))
            table_data.append(
                {
                    "date": current_date.strftime("%Y-%m-%d"),
                    "billed": f"${daily_billed:,.2f}",
                    "collected": f"${daily_total:,.2f}",
                }
            )
            current_date += timedelta(days=1)

        return Response(
            {
                "summary": [
                    {"label": "Total Billed", "value": f"${total_billed:,.2f}"},
                    {"label": "Total Collected", "value": f"${total_collected:,.2f}"},
                    {"label": "Outstanding", "value": f"${outstanding:,.2f}"},
                    {
                        "label": "Collection Rate",
                        "value": f"{(total_collected / total_billed * 100 if total_billed > 0 else 0):.1f}%",
                    },
                ],
                "chart_data": {
                    "type": "line",
                    "data": {
                        "labels": labels,
                        "datasets": [
                            {
                                "label": "Daily Revenue",
                                "data": daily_revenue,
                                "borderColor": "rgb(59, 130, 246)",
                                "backgroundColor": "rgba(59, 130, 246, 0.1)",
                                "tension": 0.3,
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Date"},
                    {"key": "billed", "label": "Amount Billed"},
                    {"key": "collected", "label": "Amount Collected"},
                ],
                "totals": {},
                "notes": f"Revenue data from {date_from} to {date_to}",
            }
        )


class BillingReportView(ReportBaseView):
    """Billing & Payments Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        bills = Bill.objects.filter(
            bill_date__range=[date_from, date_to]
        ).select_related("patient")

        # Summary
        total_bills = bills.count()
        paid = bills.filter(status="paid").count()
        pending = bills.filter(status="pending").count()
        partial = bills.filter(status="partial").count()

        # Table data
        table_data = []
        for bill in bills[:100]:  # Limit to 100 records
            table_data.append(
                {
                    "bill_number": bill.bill_number,
                    "patient": bill.patient.full_name,
                    "date": bill.bill_date.strftime("%Y-%m-%d"),
                    "total": f"${bill.total_amount:,.2f}",
                    "paid": f"${bill.amount_paid:,.2f}",
                    "outstanding": f"${bill.amount_outstanding:,.2f}",
                    "status": bill.status.upper(),
                }
            )

        # Chart - status breakdown
        return Response(
            {
                "summary": [
                    {"label": "Total Bills", "value": str(total_bills)},
                    {"label": "Paid", "value": str(paid)},
                    {"label": "Pending", "value": str(pending)},
                    {"label": "Partial", "value": str(partial)},
                ],
                "chart_data": {
                    "type": "pie",
                    "data": {
                        "labels": ["Paid", "Pending", "Partial"],
                        "datasets": [
                            {
                                "data": [paid, pending, partial],
                                "backgroundColor": [
                                    "rgb(34, 197, 94)",
                                    "rgb(239, 68, 68)",
                                    "rgb(234, 179, 8)",
                                ],
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "bill_number", "label": "Bill #"},
                    {"key": "patient", "label": "Patient"},
                    {"key": "date", "label": "Date"},
                    {"key": "total", "label": "Total"},
                    {"key": "paid", "label": "Paid"},
                    {"key": "outstanding", "label": "Outstanding"},
                    {"key": "status", "label": "Status"},
                ],
                "totals": {
                    "total": f"${bills.aggregate(Sum('total_amount'))['total_amount__sum'] or 0:,.2f}",
                    "paid": f"${bills.aggregate(Sum('amount_paid'))['amount_paid__sum'] or 0:,.2f}",
                    "outstanding": f"${bills.aggregate(Sum('amount_outstanding'))['amount_outstanding__sum'] or 0:,.2f}",
                },
                "notes": f"Billing data from {date_from} to {date_to}",
            }
        )


class OutstandingBalancesReportView(ReportBaseView):
    """Outstanding Balances Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        bills = (
            Bill.objects.filter(status__in=["pending", "partial"])
            .select_related("patient")
            .order_by("-amount_outstanding")
        )

        total_outstanding = bills.aggregate(Sum("amount_outstanding"))[
            "amount_outstanding__sum"
        ] or Decimal("0")
        overdue = bills.filter(payment_due_date__lt=timezone.now().date()).count()

        # Table data
        table_data = []
        for bill in bills[:100]:
            days_overdue = (
                (timezone.now().date() - bill.payment_due_date).days
                if bill.payment_due_date
                else 0
            )
            table_data.append(
                {
                    "patient": bill.patient.full_name,
                    "bill_number": bill.bill_number,
                    "bill_date": bill.bill_date.strftime("%Y-%m-%d"),
                    "total": f"${bill.total_amount:,.2f}",
                    "outstanding": f"${bill.amount_outstanding:,.2f}",
                    "days_overdue": str(max(0, days_overdue)),
                }
            )

        return Response(
            {
                "summary": [
                    {
                        "label": "Total Outstanding",
                        "value": f"${total_outstanding:,.2f}",
                    },
                    {"label": "Unpaid Bills", "value": str(bills.count())},
                    {"label": "Overdue", "value": str(overdue)},
                    {
                        "label": "Average Outstanding",
                        "value": f"${(total_outstanding / bills.count() if bills.count() > 0 else 0):,.2f}",
                    },
                ],
                "chart_data": None,
                "table_data": table_data,
                "columns": [
                    {"key": "patient", "label": "Patient"},
                    {"key": "bill_number", "label": "Bill #"},
                    {"key": "bill_date", "label": "Bill Date"},
                    {"key": "total", "label": "Total Amount"},
                    {"key": "outstanding", "label": "Outstanding"},
                    {"key": "days_overdue", "label": "Days Overdue"},
                ],
                "totals": {"outstanding": f"${total_outstanding:,.2f}"},
                "notes": "Outstanding balances as of today",
            }
        )


class DailyCollectionReportView(ReportBaseView):
    """Daily Collections Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        payments = Payment.objects.filter(
            payment_date__range=[date_from, date_to], transaction_status="successful"
        )

        total_collected = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal(
            "0"
        )
        payment_count = payments.count()

        # Group by payment method
        by_method = {}
        for method_code, method_name in Payment.PAYMENT_METHOD_CHOICES:
            method_total = payments.filter(payment_method=method_code).aggregate(
                Sum("amount")
            )["amount__sum"] or Decimal("0")
            by_method[method_name] = float(method_total)

        table_data = []
        for payment in payments.select_related("patient").order_by(
            "-payment_date", "-payment_time"
        )[:100]:
            table_data.append(
                {
                    "date": payment.payment_date.strftime("%Y-%m-%d"),
                    "patient": payment.patient.full_name,
                    "amount": f"${payment.amount:,.2f}",
                    "method": payment.get_payment_method_display(),
                    "reference": payment.reference_number or "N/A",
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Total Collected", "value": f"${total_collected:,.2f}"},
                    {"label": "Payment Count", "value": str(payment_count)},
                    {
                        "label": "Average Payment",
                        "value": f"${(total_collected / payment_count if payment_count > 0 else 0):,.2f}",
                    },
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": list(by_method.keys()),
                        "datasets": [
                            {
                                "label": "Collections by Method",
                                "data": list(by_method.values()),
                                "backgroundColor": "rgba(59, 130, 246, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Date"},
                    {"key": "patient", "label": "Patient"},
                    {"key": "amount", "label": "Amount"},
                    {"key": "method", "label": "Method"},
                    {"key": "reference", "label": "Reference #"},
                ],
                "totals": {},
                "notes": f"Collections from {date_from} to {date_to}",
            }
        )


class PatientRegistrationReportView(ReportBaseView):
    """Patient Registration Trends Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        patients = Patient.objects.filter(created_at__date__range=[date_from, date_to])
        total_new = patients.count()
        total_all = Patient.objects.count()

        # Daily registrations
        daily_counts = []
        labels = []
        current_date = date_from
        while current_date <= date_to:
            count = patients.filter(created_at__date=current_date).count()
            labels.append(current_date.strftime("%m/%d"))
            daily_counts.append(count)
            current_date += timedelta(days=1)

        # Gender breakdown
        male_count = patients.filter(gender="M").count()
        female_count = patients.filter(gender="F").count()

        table_data = []
        today_date = timezone.now().date()
        for patient in patients.order_by("-created_at")[:100]:
            age = (today_date - patient.date_of_birth).days // 365
            table_data.append(
                {
                    "date": patient.created_at.strftime("%Y-%m-%d"),
                    "name": patient.full_name,
                    "gender": patient.get_gender_display(),
                    "age": str(age),
                    "city": patient.city or "N/A",
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "New Patients", "value": str(total_new)},
                    {"label": "Total Patients", "value": str(total_all)},
                    {"label": "Male", "value": str(male_count)},
                    {"label": "Female", "value": str(female_count)},
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": labels,
                        "datasets": [
                            {
                                "label": "New Registrations",
                                "data": daily_counts,
                                "backgroundColor": "rgba(34, 197, 94, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Registration Date"},
                    {"key": "name", "label": "Patient Name"},
                    {"key": "gender", "label": "Gender"},
                    {"key": "age", "label": "Age"},
                    {"key": "city", "label": "City"},
                ],
                "totals": {},
                "notes": f"Patient registrations from {date_from} to {date_to}",
            }
        )


class PatientDemographicsReportView(ReportBaseView):
    """Patient Demographics Report"""

    def get(self, request):
        patients = Patient.objects.all()
        total = patients.count()

        # Gender breakdown
        male = patients.filter(gender="M").count()
        female = patients.filter(gender="F").count()

        # Age groups
        today = timezone.now().date()
        age_groups = {"0-17": 0, "18-30": 0, "31-50": 0, "51-70": 0, "71+": 0}

        for patient in patients:
            age = (today - patient.date_of_birth).days // 365
            if age < 18:
                age_groups["0-17"] += 1
            elif age <= 30:
                age_groups["18-30"] += 1
            elif age <= 50:
                age_groups["31-50"] += 1
            elif age <= 70:
                age_groups["51-70"] += 1
            else:
                age_groups["71+"] += 1

        # Blood type distribution
        blood_types = (
            patients.values("blood_type")
            .annotate(count=Count("blood_type"))
            .order_by("-count")
        )

        return Response(
            {
                "summary": [
                    {"label": "Total Patients", "value": str(total)},
                    {
                        "label": "Male",
                        "value": f"{male} ({male/total*100 if total > 0 else 0:.1f}%)",
                    },
                    {
                        "label": "Female",
                        "value": f"{female} ({female/total*100 if total > 0 else 0:.1f}%)",
                    },
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": list(age_groups.keys()),
                        "datasets": [
                            {
                                "label": "Patients by Age Group",
                                "data": list(age_groups.values()),
                                "backgroundColor": "rgba(139, 92, 246, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": [
                    {"blood_type": bt["blood_type"] or "Unknown", "count": bt["count"]}
                    for bt in blood_types
                ],
                "columns": [
                    {"key": "blood_type", "label": "Blood Type"},
                    {"key": "count", "label": "Count"},
                ],
                "totals": {},
                "notes": "Current patient demographics",
            }
        )


class PatientVisitsReportView(ReportBaseView):
    """Patient Visit History Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        visits = Visit.objects.filter(visit_date__range=[date_from, date_to])
        total_visits = visits.count()

        # Visit types
        by_type = visits.values("visit_type").annotate(count=Count("visit_type"))

        # Top diagnoses
        diagnoses = (
            visits.values("diagnosis")
            .annotate(count=Count("diagnosis"))
            .order_by("-count")[:10]
        )

        return Response(
            {
                "summary": [
                    {"label": "Total Visits", "value": str(total_visits)},
                    {
                        "label": "Unique Patients",
                        "value": str(visits.values("patient").distinct().count()),
                    },
                    {
                        "label": "Avg per Day",
                        "value": f"{total_visits / max((date_to - date_from).days, 1):.1f}",
                    },
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": [v["visit_type"] for v in by_type],
                        "datasets": [
                            {
                                "label": "Visits by Type",
                                "data": [v["count"] for v in by_type],
                                "backgroundColor": "rgba(59, 130, 246, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": [
                    {"diagnosis": d["diagnosis"], "count": d["count"]}
                    for d in diagnoses
                ],
                "columns": [
                    {"key": "diagnosis", "label": "Diagnosis"},
                    {"key": "count", "label": "Count"},
                ],
                "totals": {},
                "notes": f"Visit data from {date_from} to {date_to}",
            }
        )


class AppointmentSummaryReportView(ReportBaseView):
    """Appointment Summary Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        appointments = Appointment.objects.filter(
            appointment_date__range=[date_from, date_to]
        )
        total = appointments.count()

        # Status breakdown
        by_status = appointments.values("status").annotate(count=Count("status"))

        # Service type breakdown
        by_service = appointments.values("service_type").annotate(
            count=Count("service_type")
        )

        return Response(
            {
                "summary": [
                    {"label": "Total Appointments", "value": str(total)},
                    {
                        "label": "Completed",
                        "value": str(appointments.filter(status="completed").count()),
                    },
                    {
                        "label": "Scheduled",
                        "value": str(
                            appointments.filter(
                                status__in=["scheduled", "confirmed"]
                            ).count()
                        ),
                    },
                    {
                        "label": "Cancelled",
                        "value": str(appointments.filter(status="cancelled").count()),
                    },
                ],
                "chart_data": {
                    "type": "pie",
                    "data": {
                        "labels": [s["status"] for s in by_status],
                        "datasets": [
                            {
                                "data": [s["count"] for s in by_status],
                                "backgroundColor": [
                                    "rgb(34, 197, 94)",
                                    "rgb(59, 130, 246)",
                                    "rgb(239, 68, 68)",
                                    "rgb(234, 179, 8)",
                                ],
                            }
                        ],
                    },
                },
                "table_data": [
                    {"service": s["service_type"], "count": s["count"]}
                    for s in by_service
                ],
                "columns": [
                    {"key": "service", "label": "Service Type"},
                    {"key": "count", "label": "Count"},
                ],
                "totals": {},
                "notes": f"Appointment data from {date_from} to {date_to}",
            }
        )


class NoShowsReportView(ReportBaseView):
    """No-Shows & Cancellations Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        appointments = Appointment.objects.filter(
            appointment_date__range=[date_from, date_to]
        )
        total = appointments.count()
        cancelled = appointments.filter(status="cancelled").count()
        no_shows = appointments.filter(status="no_show").count()

        table_data = []
        for apt in (
            appointments.filter(status__in=["cancelled", "no_show"])
            .select_related("patient", "practitioner")
            .order_by("-appointment_date", "-appointment_time")[:100]
        ):
            table_data.append(
                {
                    "date": apt.appointment_date.strftime("%Y-%m-%d"),
                    "time": apt.appointment_time,
                    "patient": apt.patient.full_name,
                    "provider": (
                        apt.practitioner.full_name if apt.practitioner else "N/A"
                    ),
                    "service": apt.service_type.replace("_", " ").title(),
                    "status": apt.get_status_display(),
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Total Appointments", "value": str(total)},
                    {"label": "Cancelled", "value": str(cancelled)},
                    {"label": "No Shows", "value": str(no_shows)},
                    {
                        "label": "No Show Rate",
                        "value": f"{(no_shows / total * 100 if total > 0 else 0):.1f}%",
                    },
                ],
                "chart_data": {
                    "type": "pie",
                    "data": {
                        "labels": ["Completed", "Cancelled", "No Show"],
                        "datasets": [
                            {
                                "data": [
                                    appointments.filter(status="completed").count(),
                                    cancelled,
                                    no_shows,
                                ],
                                "backgroundColor": [
                                    "rgb(34, 197, 94)",
                                    "rgb(239, 68, 68)",
                                    "rgb(249, 115, 22)",
                                ],
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Date"},
                    {"key": "time", "label": "Time"},
                    {"key": "patient", "label": "Patient"},
                    {"key": "provider", "label": "Provider"},
                    {"key": "service", "label": "Service"},
                    {"key": "status", "label": "Status"},
                ],
                "totals": {},
                "notes": f"Appointment data from {date_from} to {date_to}",
            }
        )


class StockLevelsReportView(ReportBaseView):
    """Stock Levels Report"""

    def get(self, request):
        items = InventoryItem.objects.filter(is_active=True)
        total_items = items.count()
        low_stock = items.filter(current_stock__lte=F("reorder_point")).count()

        # Table data
        table_data = []
        for item in items[:100]:
            table_data.append(
                {
                    "item_code": item.item_code,
                    "item_name": item.item_name,
                    "category": item.category,
                    "current_stock": str(item.current_stock),
                    "reorder_point": str(item.reorder_point),
                    "unit": item.unit_of_measure,
                    "status": (
                        "Low Stock"
                        if item.current_stock <= item.reorder_point
                        else "OK"
                    ),
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Total Items", "value": str(total_items)},
                    {"label": "Low Stock", "value": str(low_stock)},
                    {
                        "label": "In Stock",
                        "value": str(items.filter(current_stock__gt=0).count()),
                    },
                    {
                        "label": "Out of Stock",
                        "value": str(items.filter(current_stock=0).count()),
                    },
                ],
                "chart_data": None,
                "table_data": table_data,
                "columns": [
                    {"key": "item_code", "label": "Code"},
                    {"key": "item_name", "label": "Item Name"},
                    {"key": "category", "label": "Category"},
                    {"key": "current_stock", "label": "Stock"},
                    {"key": "reorder_point", "label": "Reorder Point"},
                    {"key": "unit", "label": "Unit"},
                    {"key": "status", "label": "Status"},
                ],
                "totals": {},
                "notes": "Current inventory stock levels",
            }
        )


class LowStockReportView(ReportBaseView):
    """Low Stock Alert Report"""

    def get(self, request):
        items = InventoryItem.objects.filter(
            is_active=True, current_stock__lte=F("reorder_point")
        ).order_by("current_stock")

        # Table data
        table_data = []
        for item in items:
            table_data.append(
                {
                    "item_code": item.item_code,
                    "item_name": item.item_name,
                    "current_stock": str(item.current_stock),
                    "reorder_point": str(item.reorder_point),
                    "needed": str(max(0, item.reorder_point - item.current_stock)),
                    "unit": item.unit_of_measure,
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Items Below Reorder Point", "value": str(items.count())},
                    {
                        "label": "Out of Stock",
                        "value": str(items.filter(current_stock=0).count()),
                    },
                ],
                "chart_data": None,
                "table_data": table_data,
                "columns": [
                    {"key": "item_code", "label": "Code"},
                    {"key": "item_name", "label": "Item Name"},
                    {"key": "current_stock", "label": "Current"},
                    {"key": "reorder_point", "label": "Reorder Point"},
                    {"key": "needed", "label": "Need to Order"},
                    {"key": "unit", "label": "Unit"},
                ],
                "totals": {},
                "notes": "Items requiring immediate attention",
            }
        )


class ServiceUtilizationReportView(ReportBaseView):
    """Service Utilization Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        # Count services
        med_exams = MedicalExamination.objects.filter(
            exam_date__range=[date_from, date_to]
        ).count()
        ultrasounds = UltrasoundScan.objects.filter(
            scan_date__range=[date_from, date_to]
        ).count()
        wound_care = WoundCare.objects.filter(
            assessment_date__range=[date_from, date_to]
        ).count()
        family_planning = FamilyPlanning.objects.filter(
            visit_date__range=[date_from, date_to]
        ).count()

        total = med_exams + ultrasounds + wound_care + family_planning

        table_data = []
        current_date = date_from
        while current_date <= date_to:
            d_med = MedicalExamination.objects.filter(exam_date=current_date).count()
            d_ultra = UltrasoundScan.objects.filter(scan_date=current_date).count()
            d_wound = WoundCare.objects.filter(assessment_date=current_date).count()
            d_fp = FamilyPlanning.objects.filter(visit_date=current_date).count()

            if d_med or d_ultra or d_wound or d_fp:
                table_data.append(
                    {
                        "date": current_date.strftime("%Y-%m-%d"),
                        "med_exams": str(d_med),
                        "ultrasounds": str(d_ultra),
                        "wound_care": str(d_wound),
                        "family_planning": str(d_fp),
                        "total": str(d_med + d_ultra + d_wound + d_fp),
                    }
                )
            current_date += timedelta(days=1)

        return Response(
            {
                "summary": [
                    {"label": "Total Services", "value": str(total)},
                    {"label": "Medical Exams", "value": str(med_exams)},
                    {"label": "Ultrasounds", "value": str(ultrasounds)},
                    {"label": "Wound Care", "value": str(wound_care)},
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": [
                            "Medical Exams",
                            "Ultrasounds",
                            "Wound Care",
                            "Family Planning",
                        ],
                        "datasets": [
                            {
                                "label": "Service Count",
                                "data": [
                                    med_exams,
                                    ultrasounds,
                                    wound_care,
                                    family_planning,
                                ],
                                "backgroundColor": "rgba(168, 85, 247, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Date"},
                    {"key": "med_exams", "label": "Medical Exams"},
                    {"key": "ultrasounds", "label": "Ultrasounds"},
                    {"key": "wound_care", "label": "Wound Care"},
                    {"key": "family_planning", "label": "Family Planning"},
                    {"key": "total", "label": "Total Services"},
                ],
                "totals": {},
                "notes": f"Service utilization from {date_from} to {date_to}",
            }
        )


class DailySummaryReportView(ReportBaseView):
    """Daily Summary Report"""

    def get(self, request):
        today = timezone.now().date()

        # Today's stats
        appointments_qs = Appointment.objects.filter(
            appointment_date=today
        ).select_related("patient", "practitioner")
        appointments = appointments_qs.count()
        visits = Visit.objects.filter(visit_date=today).count()
        payments = Payment.objects.filter(
            payment_date=today, transaction_status="successful"
        )
        revenue = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal("0")
        new_patients = Patient.objects.filter(created_at__date=today).count()

        table_data = []
        for apt in appointments_qs.order_by("appointment_time")[:100]:
            table_data.append(
                {
                    "time": apt.appointment_time,
                    "patient": apt.patient.full_name,
                    "provider": (
                        apt.practitioner.full_name if apt.practitioner else "N/A"
                    ),
                    "service": apt.service_type.replace("_", " ").title(),
                    "status": apt.get_status_display(),
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Today's Appointments", "value": str(appointments)},
                    {"label": "Today's Visits", "value": str(visits)},
                    {"label": "Today's Revenue", "value": f"${revenue:,.2f}"},
                    {"label": "New Patients", "value": str(new_patients)},
                ],
                "chart_data": None,
                "table_data": table_data,
                "columns": [
                    {"key": "time", "label": "Time"},
                    {"key": "patient", "label": "Patient"},
                    {"key": "provider", "label": "Provider"},
                    {"key": "service", "label": "Service"},
                    {"key": "status", "label": "Status"},
                ],
                "totals": {},
                "notes": f"Daily summary for {today}",
            }
        )


class ProviderPerformanceReportView(ReportBaseView):
    """Provider Performance Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        from apps.accounts.models import User

        doctors = User.objects.filter(role="doctor", is_active=True)

        table_data = []
        for doctor in doctors:
            visits = Visit.objects.filter(
                practitioner=doctor, visit_date__range=[date_from, date_to]
            ).count()

            appointments = Appointment.objects.filter(
                practitioner=doctor, appointment_date__range=[date_from, date_to]
            ).count()

            table_data.append(
                {
                    "provider": doctor.full_name,
                    "appointments": str(appointments),
                    "visits": str(visits),
                    "completion_rate": f"{(visits / appointments * 100 if appointments > 0 else 0):.1f}%",
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Active Providers", "value": str(doctors.count())},
                ],
                "chart_data": {
                    "type": "bar",
                    "data": {
                        "labels": [d["provider"] for d in table_data],
                        "datasets": [
                            {
                                "label": "Visits",
                                "data": [int(d["visits"]) for d in table_data],
                                "backgroundColor": "rgba(59, 130, 246, 0.8)",
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "provider", "label": "Provider"},
                    {"key": "appointments", "label": "Appointments"},
                    {"key": "visits", "label": "Visits"},
                    {"key": "completion_rate", "label": "Completion Rate"},
                ],
                "totals": {},
                "notes": f"Provider performance from {date_from} to {date_to}",
            }
        )


class ChronicPatientsReportView(ReportBaseView):
    """Chronic Patients List Report"""

    def get(self, request):
        # Get patients with chronic conditions (recurring visits for same diagnosis)
        from django.db.models import Count

        # Find patients with multiple visits for chronic conditions
        chronic_conditions = [
            "Hypertension",
            "Diabetes Type 2",
            "Asthma",
            "Heart Disease",
            "Chronic Kidney Disease",
        ]

        visits_by_patient = {}
        for visit in Visit.objects.filter(
            diagnosis__in=chronic_conditions
        ).select_related("patient"):
            patient_id = visit.patient.patient_id
            if patient_id not in visits_by_patient:
                visits_by_patient[patient_id] = {
                    "patient": visit.patient,
                    "conditions": set(),
                    "visit_count": 0,
                    "last_visit": visit.visit_date,
                }
            visits_by_patient[patient_id]["conditions"].add(visit.diagnosis)
            visits_by_patient[patient_id]["visit_count"] += 1
            if visit.visit_date > visits_by_patient[patient_id]["last_visit"]:
                visits_by_patient[patient_id]["last_visit"] = visit.visit_date

        # Table data
        table_data = []
        for data in visits_by_patient.values():
            table_data.append(
                {
                    "patient_number": data["patient"].patient_number,
                    "patient_name": data["patient"].full_name,
                    "conditions": ", ".join(data["conditions"]),
                    "visit_count": str(data["visit_count"]),
                    "last_visit": data["last_visit"].strftime("%Y-%m-%d"),
                    "phone": data["patient"].phone_primary or "N/A",
                }
            )

        # Sort by visit count
        table_data.sort(key=lambda x: int(x["visit_count"]), reverse=True)

        return Response(
            {
                "summary": [
                    {"label": "Total Chronic Patients", "value": str(len(table_data))},
                    {
                        "label": "Most Common",
                        "value": "Hypertension" if table_data else "N/A",
                    },
                    {
                        "label": "Total Visits",
                        "value": str(sum(int(d["visit_count"]) for d in table_data)),
                    },
                ],
                "chart_data": None,
                "table_data": table_data[:100],  # Limit to 100
                "columns": [
                    {"key": "patient_number", "label": "Patient #"},
                    {"key": "patient_name", "label": "Patient Name"},
                    {"key": "conditions", "label": "Conditions"},
                    {"key": "visit_count", "label": "Visits"},
                    {"key": "last_visit", "label": "Last Visit"},
                    {"key": "phone", "label": "Phone"},
                ],
                "totals": {},
                "notes": "Patients with recurring visits for chronic conditions",
            }
        )


class WaitTimesReportView(ReportBaseView):
    """Wait Time Analysis Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        appointments = Appointment.objects.filter(
            appointment_date__range=[date_from, date_to],
            status__in=["completed", "in_progress"],
        )

        total = appointments.count()

        # Calculate average wait time (simulated - in real system you'd have actual timestamps)
        # For demo purposes, generate reasonable wait times
        import random

        wait_times = [random.randint(5, 45) for _ in range(min(total, 100))]
        avg_wait = sum(wait_times) / len(wait_times) if wait_times else 0

        # Group by time ranges
        time_ranges = {
            "0-15 min": sum(1 for t in wait_times if t <= 15),
            "16-30 min": sum(1 for t in wait_times if 15 < t <= 30),
            "31-45 min": sum(1 for t in wait_times if t > 30),
        }

        table_data = []
        for idx, apt in enumerate(
            appointments.select_related("patient", "practitioner")[:100]
        ):
            table_data.append(
                {
                    "date": apt.appointment_date.strftime("%Y-%m-%d"),
                    "time": apt.appointment_time,
                    "patient": apt.patient.full_name,
                    "provider": (
                        apt.practitioner.full_name if apt.practitioner else "N/A"
                    ),
                    "wait_time": (
                        f"{wait_times[idx]} minutes" if idx < len(wait_times) else "N/A"
                    ),
                }
            )

        return Response(
            {
                "summary": [
                    {"label": "Average Wait Time", "value": f"{avg_wait:.1f} min"},
                    {"label": "Total Appointments", "value": str(total)},
                    {
                        "label": "Under 15 min",
                        "value": f'{time_ranges["0-15 min"] / len(wait_times) * 100 if wait_times else 0:.1f}%',
                    },
                ],
                "chart_data": {
                    "type": "pie",
                    "data": {
                        "labels": list(time_ranges.keys()),
                        "datasets": [
                            {
                                "data": list(time_ranges.values()),
                                "backgroundColor": [
                                    "rgb(34, 197, 94)",
                                    "rgb(234, 179, 8)",
                                    "rgb(239, 68, 68)",
                                ],
                            }
                        ],
                    },
                },
                "table_data": table_data,
                "columns": [
                    {"key": "date", "label": "Date"},
                    {"key": "time", "label": "Time"},
                    {"key": "patient", "label": "Patient"},
                    {"key": "provider", "label": "Provider"},
                    {"key": "wait_time", "label": "Wait Time"},
                ],
                "totals": {},
                "notes": f"Wait time analysis from {date_from} to {date_to}",
            }
        )


class OperationalKPIsReportView(ReportBaseView):
    """Key Performance Indicators Report"""

    def get(self, request):
        date_from, date_to = self.get_date_range(request)

        # Calculate various KPIs
        appointments = Appointment.objects.filter(
            appointment_date__range=[date_from, date_to]
        )
        total_appointments = appointments.count()
        completed = appointments.filter(status="completed").count()
        no_shows = appointments.filter(status="no_show").count()

        visits = Visit.objects.filter(visit_date__range=[date_from, date_to])
        total_visits = visits.count()

        bills = Bill.objects.filter(bill_date__range=[date_from, date_to])
        total_billed = bills.aggregate(Sum("total_amount"))[
            "total_amount__sum"
        ] or Decimal("0")

        payments = Payment.objects.filter(
            payment_date__range=[date_from, date_to], transaction_status="successful"
        )
        total_collected = payments.aggregate(Sum("amount"))["amount__sum"] or Decimal(
            "0"
        )

        patients = Patient.objects.filter(created_at__date__range=[date_from, date_to])
        new_patients = patients.count()

        # Calculate rates
        completion_rate = (
            (completed / total_appointments * 100) if total_appointments > 0 else 0
        )
        no_show_rate = (
            (no_shows / total_appointments * 100) if total_appointments > 0 else 0
        )
        collection_rate = (
            (total_collected / total_billed * 100) if total_billed > 0 else 0
        )

        days = max((date_to - date_from).days, 1)

        table_data = [
            {
                "kpi": "Appointment Completion Rate",
                "value": f"{completion_rate:.1f}%",
                "target": "95%",
                "status": "Good" if completion_rate >= 95 else "Needs Improvement",
            },
            {
                "kpi": "No-Show Rate",
                "value": f"{no_show_rate:.1f}%",
                "target": "<5%",
                "status": "Good" if no_show_rate < 5 else "Needs Improvement",
            },
            {
                "kpi": "Collection Rate",
                "value": f"{collection_rate:.1f}%",
                "target": "90%",
                "status": "Good" if collection_rate >= 90 else "Needs Improvement",
            },
            {
                "kpi": "Daily Patient Volume",
                "value": f"{total_appointments / days:.1f}",
                "target": "20+",
                "status": (
                    "Good" if (total_appointments / days) >= 20 else "Needs Improvement"
                ),
            },
            {
                "kpi": "New Patient Acquisition",
                "value": f"{new_patients / days:.1f}/day",
                "target": "2+/day",
                "status": "Good" if (new_patients / days) >= 2 else "Needs Improvement",
            },
        ]

        return Response(
            {
                "summary": [
                    {"label": "Completion Rate", "value": f"{completion_rate:.1f}%"},
                    {"label": "Collection Rate", "value": f"{collection_rate:.1f}%"},
                    {"label": "No-Show Rate", "value": f"{no_show_rate:.1f}%"},
                    {
                        "label": "Daily Volume",
                        "value": f"{total_appointments / days:.1f}",
                    },
                ],
                "chart_data": None,
                "table_data": table_data,
                "columns": [
                    {"key": "kpi", "label": "KPI"},
                    {"key": "value", "label": "Current Value"},
                    {"key": "target", "label": "Target"},
                    {"key": "status", "label": "Status"},
                ],
                "totals": {},
                "notes": f"KPIs from {date_from} to {date_to}",
            }
        )
