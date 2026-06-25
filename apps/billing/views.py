from decimal import Decimal

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.utils import timezone
from django.utils.html import escape as html_escape

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from welspring.permissions import CanManageBilling

from .models import Bill, BillItem, MedicalAidClaim, Payment, ServicePrice
from .serializers import (
    BillCreateSerializer,
    BillItemSerializer,
    BillListSerializer,
    BillSerializer,
    MedicalAidClaimListSerializer,
    MedicalAidClaimSerializer,
    PaymentCreateSerializer,
    PaymentListSerializer,
    PaymentSerializer,
    ServicePriceListSerializer,
    ServicePriceSerializer,
)


class BillViewSet(viewsets.ModelViewSet):
    """
    API endpoint for bills/invoices

    list: Get all bills
    create: Create new bill with items
    retrieve: Get bill details with items
    update: Update bill
    partial_update: Partially update bill
    destroy: Delete bill
    pending: Get unpaid/partially paid bills
    overdue: Get overdue bills
    by_patient: Get patient's bills
    stats: Get billing statistics
    """

    queryset = Bill.objects.all()
    permission_classes = [CanManageBilling]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["patient", "status", "bill_date", "created_by"]
    search_fields = [
        "bill_number",
        "patient__first_name",
        "patient__last_name",
        "patient__patient_number",
    ]
    ordering_fields = ["bill_date", "total_amount", "amount_outstanding", "created_at"]
    ordering = ["-bill_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return BillListSerializer
        elif self.action == "create":
            return BillCreateSerializer
        return BillSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get unpaid or partially paid bills"""
        queryset = self.queryset.filter(status__in=["pending", "partial"])

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = BillListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = BillListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def overdue(self, request):
        """Get overdue bills (past due date and not fully paid)"""
        today = timezone.now().date()
        queryset = self.queryset.filter(
            payment_due_date__lt=today, status__in=["pending", "partial"]
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = BillListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = BillListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get bills for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = BillSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = BillSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get billing statistics for display cards"""
        today = timezone.now().date()

        # Get all non-cancelled bills
        all_bills = self.queryset.exclude(status="cancelled")

        # Total count of bills
        total_count = all_bills.count()

        # Total amount paid across all bills
        total_paid = all_bills.aggregate(Sum("amount_paid"))[
            "amount_paid__sum"
        ] or Decimal("0.00")

        # Total outstanding across all bills
        total_outstanding = all_bills.aggregate(Sum("amount_outstanding"))[
            "amount_outstanding__sum"
        ] or Decimal("0.00")

        # Overdue amount (bills past due date that aren't fully paid)
        overdue_bills = all_bills.filter(
            payment_due_date__lt=today, status__in=["pending", "partial"]
        )
        overdue_amount = overdue_bills.aggregate(Sum("amount_outstanding"))[
            "amount_outstanding__sum"
        ] or Decimal("0.00")

        # Get today's payments
        from .models import Payment

        today_payments = Payment.objects.filter(
            payment_date=today, transaction_status="successful"
        )
        today_paid = today_payments.aggregate(Sum("amount"))["amount__sum"] or Decimal(
            "0.00"
        )

        # Return flat structure that template expects
        stats = {
            "total": total_count,
            "total_paid": f"{total_paid:.2f}",
            "today_paid": f"{today_paid:.2f}",
            "outstanding": f"{total_outstanding:.2f}",
            "overdue": f"{overdue_amount:.2f}",
            # Also include detailed stats for other use cases
            "details": {
                "pending_count": all_bills.filter(status="pending").count(),
                "partial_count": all_bills.filter(status="partial").count(),
                "paid_count": all_bills.filter(status="paid").count(),
                "overdue_count": overdue_bills.count(),
            },
        }

        return Response(stats)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        """Cancel a bill"""
        bill = self.get_object()

        if bill.status == "paid":
            return Response(
                {"error": "Cannot cancel a fully paid bill"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        bill.status = "cancelled"
        bill.save()

        return Response(
            {
                "message": "Bill cancelled successfully",
                "bill": BillSerializer(bill).data,
            }
        )

    @action(detail=True, methods=["get"])
    def print(self, request, pk=None):
        """Get printable bill/invoice with all items"""
        from django.conf import settings
        from django.http import HttpResponse

        bill = self.get_object()
        sym = settings.CLINIC_CURRENCY_SYMBOL  # currency shown on the invoice

        # Build line items table rows
        items_html = ""
        for item in bill.items.all():
            items_html += f"""
                <tr>
                    <td>{html_escape(item.get_service_type_display())}</td>
                    <td>{html_escape(item.description)}</td>
                    <td class="text-center">{item.quantity}</td>
                    <td class="text-right">{sym} {item.unit_price:,.2f}</td>
                    <td class="text-right">{sym} {item.total_price:,.2f}</td>
                </tr>
            """

        # Get payments for this bill
        payments_html = ""
        payments = bill.payments.filter(transaction_status="successful")
        if payments.exists():
            payment_rows = ""
            for payment in payments:
                payment_rows += f"""
                    <tr>
                        <td>{payment.payment_date.strftime('%d %B %Y')}</td>
                        <td>{html_escape(payment.get_payment_method_display())}</td>
                        <td>{html_escape(payment.reference_number or '-')}</td>
                        <td class="text-right">{sym} {payment.amount:,.2f}</td>
                    </tr>
                """
            payments_html = f"""
            <div class="section">
                <h3>Payment History</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Date</th>
                            <th>Method</th>
                            <th>Reference</th>
                            <th class="text-right">Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                        {payment_rows}
                    </tbody>
                </table>
            </div>
            """

        # Status badge color
        status_colors = {
            "pending": "#f59e0b",
            "partial": "#3b82f6",
            "paid": "#10b981",
            "cancelled": "#ef4444",
        }
        status_color = status_colors.get(bill.status, "#666")

        html_content = f"""
        <!DOCTYPE html>
        <html>
        <head>
            <title>Invoice {html_escape(bill.bill_number)}</title>
            <style>
                body {{
                    font-family: 'Segoe UI', Arial, sans-serif;
                    margin: 0;
                    padding: 20px;
                    background: white;
                    font-size: 11pt;
                    line-height: 1.4;
                }}
                .header {{
                    display: flex;
                    justify-content: space-between;
                    align-items: flex-start;
                    border-bottom: 2px solid #10b981;
                    padding-bottom: 15px;
                    margin-bottom: 20px;
                }}
                .logo-section h1 {{
                    color: #10b981;
                    margin: 0;
                    font-size: 24pt;
                }}
                .logo-section p {{
                    margin: 5px 0;
                    color: #666;
                    font-size: 10pt;
                }}
                .invoice-title {{
                    text-align: right;
                }}
                .invoice-title h2 {{
                    margin: 0;
                    color: #333;
                    font-size: 20pt;
                }}
                .invoice-number {{
                    font-size: 14pt;
                    color: #666;
                    margin-top: 5px;
                }}
                .status-badge {{
                    display: inline-block;
                    padding: 4px 12px;
                    border-radius: 20px;
                    color: white;
                    font-weight: bold;
                    font-size: 10pt;
                    margin-top: 10px;
                    background: {status_color};
                }}
                .info-section {{
                    display: flex;
                    justify-content: space-between;
                    margin-bottom: 25px;
                }}
                .bill-to, .bill-details {{
                    width: 48%;
                }}
                .bill-to h3, .bill-details h3 {{
                    color: #166534;
                    margin: 0 0 10px 0;
                    font-size: 12pt;
                    border-bottom: 1px solid #ddd;
                    padding-bottom: 5px;
                }}
                .bill-to p, .bill-details p {{
                    margin: 5px 0;
                }}
                .bill-to .patient-name {{
                    font-weight: bold;
                    font-size: 12pt;
                }}
                table {{
                    width: 100%;
                    border-collapse: collapse;
                    margin-bottom: 20px;
                }}
                table th, table td {{
                    border: 1px solid #ddd;
                    padding: 10px;
                    text-align: left;
                }}
                table th {{
                    background: #f0fdf4;
                    font-weight: bold;
                    color: #166534;
                }}
                .text-right {{
                    text-align: right;
                }}
                .text-center {{
                    text-align: center;
                }}
                .totals-section {{
                    display: flex;
                    justify-content: flex-end;
                }}
                .totals-table {{
                    width: 300px;
                }}
                .totals-table td {{
                    padding: 8px 12px;
                }}
                .totals-table .label {{
                    text-align: left;
                    color: #666;
                }}
                .totals-table .value {{
                    text-align: right;
                    font-weight: bold;
                }}
                .totals-table .total-row {{
                    background: #f0fdf4;
                    font-size: 14pt;
                }}
                .totals-table .total-row .value {{
                    color: #166534;
                }}
                .totals-table .outstanding-row {{
                    background: #fef3c7;
                }}
                .totals-table .outstanding-row .value {{
                    color: #d97706;
                }}
                .section {{
                    margin-bottom: 20px;
                }}
                .section h3 {{
                    color: #166534;
                    margin: 0 0 10px 0;
                    font-size: 12pt;
                    border-bottom: 1px solid #ddd;
                    padding-bottom: 5px;
                }}
                .notes {{
                    background: #f9fafb;
                    padding: 15px;
                    border-radius: 8px;
                    margin-top: 20px;
                }}
                .notes h3 {{
                    margin: 0 0 10px 0;
                    color: #666;
                }}
                .footer {{
                    margin-top: 40px;
                    text-align: center;
                    color: #666;
                    font-size: 10pt;
                    border-top: 1px solid #ddd;
                    padding-top: 15px;
                }}
                @media print {{
                    body {{ margin: 0; padding: 15px; }}
                    .no-print {{ display: none; }}
                }}
            </style>
        </head>
        <body>
            <div class="header">
                <div class="logo-section">
                    <h1>{html_escape(settings.CLINIC_NAME)}</h1>
                    <p>{html_escape(settings.CLINIC_TAGLINE)}</p>
                    <p>Tel: {html_escape(settings.CLINIC_PHONE)} | Email: {html_escape(settings.CLINIC_EMAIL)}</p>
                    {f'<p>VAT No: {html_escape(settings.CLINIC_VAT_NO)}</p>' if settings.CLINIC_VAT_NO else ''}
                </div>
                <div class="invoice-title">
                    <h2>TAX INVOICE</h2>
                    <div class="invoice-number">{html_escape(bill.bill_number)}</div>
                    <div class="status-badge">{bill.get_status_display().upper()}</div>
                </div>
            </div>

            <div class="info-section">
                <div class="bill-to">
                    <h3>Bill To</h3>
                    <p class="patient-name">{html_escape(bill.patient.get_full_name())}</p>
                    <p>Patient ID: {html_escape(bill.patient.patient_number)}</p>
                    {f'<p>Phone: {html_escape(bill.patient.phone_primary)}</p>' if bill.patient.phone_primary else ''}
                </div>
                <div class="bill-details">
                    <h3>Invoice Details</h3>
                    <p><strong>Invoice Date:</strong> {bill.bill_date.strftime('%d %B %Y')}</p>
                    {f'<p><strong>Due Date:</strong> {bill.payment_due_date.strftime("%d %B %Y")}</p>' if bill.payment_due_date else ''}
                    {f'<p><strong>Visit Reference:</strong> {bill.visit.visit_date.strftime("%d %B %Y")}</p>' if bill.visit else ''}
                </div>
            </div>

            <div class="section">
                <h3>Services & Items</h3>
                <table>
                    <thead>
                        <tr>
                            <th>Type</th>
                            <th>Description</th>
                            <th class="text-center">Qty</th>
                            <th class="text-right">Unit Price</th>
                            <th class="text-right">Amount</th>
                        </tr>
                    </thead>
                    <tbody>
                        {items_html if items_html else '<tr><td colspan="5" class="text-center">No items</td></tr>'}
                    </tbody>
                </table>
            </div>

            <div class="totals-section">
                <table class="totals-table">
                    <tr>
                        <td class="label">Subtotal</td>
                        <td class="value">{sym} {bill.subtotal:,.2f}</td>
                    </tr>
                    {f'<tr><td class="label">Tax</td><td class="value">{sym} {bill.tax_amount:,.2f}</td></tr>' if bill.tax_amount > 0 else ''}
                    {f'<tr><td class="label">Discount</td><td class="value">-{sym} {bill.discount_amount:,.2f}</td></tr>' if bill.discount_amount > 0 else ''}
                    <tr class="total-row">
                        <td class="label">Total</td>
                        <td class="value">{sym} {bill.total_amount:,.2f}</td>
                    </tr>
                    <tr>
                        <td class="label">Amount Paid</td>
                        <td class="value">{sym} {bill.amount_paid:,.2f}</td>
                    </tr>
                    <tr class="outstanding-row">
                        <td class="label">Amount Outstanding</td>
                        <td class="value">{sym} {bill.amount_outstanding:,.2f}</td>
                    </tr>
                </table>
            </div>

            {payments_html}

            {f'''<div class="notes">
                <h3>Notes</h3>
                <p>{html_escape(bill.notes)}</p>
            </div>''' if bill.notes else ''}

            <div class="footer">
                <p>Thank you for choosing {html_escape(settings.CLINIC_NAME)}</p>
                <p>Payment can be made via Cash, Card, or EFT</p>
                {f'<p>Bank Details: {html_escape(settings.CLINIC_BANK_DETAILS)}</p>' if settings.CLINIC_BANK_DETAILS else ''}
            </div>

            <script>
                window.onload = function() {{
                    window.print();
                }};
            </script>
        </body>
        </html>
        """
        return HttpResponse(html_content, content_type="text/html")


class PaymentViewSet(viewsets.ModelViewSet):
    """
    API endpoint for payments

    list: Get all payments
    create: Record new payment
    retrieve: Get payment details
    update: Update payment
    partial_update: Partially update payment
    destroy: Delete payment
    today: Get today's payments
    by_method: Get payments by payment method
    by_patient: Get patient's payments
    """

    queryset = Payment.objects.all()
    permission_classes = [CanManageBilling]
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = [
        "bill",
        "patient",
        "payment_method",
        "transaction_status",
        "payment_date",
    ]
    ordering_fields = ["payment_date", "payment_time", "amount", "created_at"]
    ordering = ["-payment_date", "-payment_time"]

    def get_serializer_class(self):
        if self.action == "list":
            return PaymentListSerializer
        elif self.action == "create":
            return PaymentCreateSerializer
        return PaymentSerializer

    @action(detail=False, methods=["get"])
    def today(self, request):
        """Get today's payments"""
        today = timezone.now().date()
        queryset = self.queryset.filter(
            payment_date=today, transaction_status="successful"
        )

        # Calculate total
        total_amount = queryset.aggregate(Sum("amount"))["amount__sum"] or Decimal(
            "0.00"
        )

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PaymentListSerializer(page, many=True)
            response = self.get_paginated_response(serializer.data)
            response.data["total_amount"] = str(total_amount)
            return response

        serializer = PaymentListSerializer(queryset, many=True)
        return Response({"results": serializer.data, "total_amount": str(total_amount)})

    @action(detail=False, methods=["get"])
    def by_method(self, request):
        """Get payments grouped by payment method"""
        today = timezone.now().date()

        # Get date range from query params
        start_date = request.query_params.get("start_date", today)
        end_date = request.query_params.get("end_date", today)

        queryset = self.queryset.filter(
            payment_date__range=[start_date, end_date], transaction_status="successful"
        )

        # Group by payment method
        by_method = {}
        for method_code, method_name in Payment.PAYMENT_METHOD_CHOICES:
            method_payments = queryset.filter(payment_method=method_code)
            total = method_payments.aggregate(Sum("amount"))["amount__sum"] or Decimal(
                "0.00"
            )
            by_method[method_code] = {
                "method_name": method_name,
                "count": method_payments.count(),
                "total_amount": str(total),
            }

        return Response(by_method)

    @action(detail=False, methods=["get"])
    def by_patient(self, request):
        """Get payments for specific patient"""
        patient_id = request.query_params.get("patient_id")
        if not patient_id:
            return Response(
                {"error": "patient_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(patient_id=patient_id)
        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = PaymentSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = PaymentSerializer(queryset, many=True)
        return Response(serializer.data)


class MedicalAidClaimViewSet(viewsets.ModelViewSet):
    """
    API endpoint for medical aid claims

    list: Get all claims
    create: Submit new claim
    retrieve: Get claim details
    update: Update claim
    partial_update: Partially update claim
    destroy: Delete claim
    pending: Get pending/submitted claims
    approve: Approve claim
    reject: Reject claim
    mark_paid: Mark claim as paid
    """

    queryset = MedicalAidClaim.objects.all()
    permission_classes = [CanManageBilling]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["patient", "medical_aid_provider", "status", "claim_date"]
    search_fields = ["reference_number", "patient__first_name", "patient__last_name"]
    ordering_fields = ["claim_date", "claim_amount", "created_at"]
    ordering = ["-claim_date"]

    def get_serializer_class(self):
        if self.action == "list":
            return MedicalAidClaimListSerializer
        return MedicalAidClaimSerializer

    @action(detail=False, methods=["get"])
    def pending(self, request):
        """Get pending/submitted claims"""
        queryset = self.queryset.filter(status="submitted")

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = MedicalAidClaimListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = MedicalAidClaimListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        """
        Approve medical aid claim
        Expects: { "approval_amount": 100.00 }
        """
        claim = self.get_object()

        if claim.status != "submitted":
            return Response(
                {"error": "Only submitted claims can be approved"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        approval_amount = request.data.get("approval_amount")
        if not approval_amount:
            return Response(
                {"error": "approval_amount is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        claim.status = "approved"
        claim.approval_amount = Decimal(str(approval_amount))
        claim.save()

        return Response(
            {
                "message": "Claim approved successfully",
                "claim": MedicalAidClaimSerializer(claim).data,
            }
        )

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        """
        Reject medical aid claim
        Expects: { "rejection_reason": "..." }
        """
        claim = self.get_object()

        if claim.status != "submitted":
            return Response(
                {"error": "Only submitted claims can be rejected"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        rejection_reason = request.data.get("rejection_reason", "")

        claim.status = "rejected"
        claim.rejection_reason = rejection_reason
        claim.save()

        return Response(
            {
                "message": "Claim rejected",
                "claim": MedicalAidClaimSerializer(claim).data,
            }
        )

    @action(detail=True, methods=["post"])
    def mark_paid(self, request, pk=None):
        """
        Mark claim as paid
        Expects: { "payment_received_date": "2025-12-01" } (optional)
        """
        claim = self.get_object()

        if claim.status not in ["approved", "partially_paid"]:
            return Response(
                {"error": "Only approved claims can be marked as paid"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            payment_date = request.data.get("payment_received_date")
            if payment_date:
                from datetime import datetime

                claim.payment_received_date = datetime.strptime(
                    payment_date, "%Y-%m-%d"
                ).date()
            else:
                claim.payment_received_date = timezone.now().date()

            claim.status = "paid"
            claim.save()

            # Record payment on the bill if approved amount exists
            if claim.approval_amount:
                Payment.objects.create(
                    bill=claim.bill,
                    patient=claim.patient,
                    amount=claim.approval_amount,
                    payment_method="medical_aid",
                    reference_number=claim.reference_number,
                    transaction_status="successful",
                    notes=f"Medical aid payment - {claim.medical_aid_provider}",
                )

        return Response(
            {
                "message": "Claim marked as paid",
                "claim": MedicalAidClaimSerializer(claim).data,
            }
        )


class ServicePriceViewSet(viewsets.ModelViewSet):
    """
    API endpoint for service prices

    list: Get all service prices
    create: Create new service price
    retrieve: Get service price details
    update: Update service price
    partial_update: Partially update service price
    destroy: Delete service price
    active: Get active services only
    by_category: Get services by category
    """

    queryset = ServicePrice.objects.all()
    # Price catalog: viewable by all staff (incl. reception for billing); writes still
    # require billing management (admin/receptionist) via CanManageBilling.
    permission_classes = [CanManageBilling]
    filter_backends = [
        DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_fields = ["category", "is_active"]
    search_fields = ["service_name", "description"]
    ordering_fields = ["service_name", "price", "created_at"]
    ordering = ["category", "service_name"]

    def get_serializer_class(self):
        if self.action == "list":
            return ServicePriceListSerializer
        return ServicePriceSerializer

    @action(detail=False, methods=["get"])
    def active(self, request):
        """Get active services only"""
        queryset = self.queryset.filter(is_active=True)

        page = self.paginate_queryset(queryset)
        if page is not None:
            serializer = ServicePriceListSerializer(page, many=True)
            return self.get_paginated_response(serializer.data)

        serializer = ServicePriceListSerializer(queryset, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def by_category(self, request):
        """Get services grouped by category"""
        category = request.query_params.get("category")
        if not category:
            return Response(
                {"error": "category parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        queryset = self.queryset.filter(category=category, is_active=True)
        serializer = ServicePriceSerializer(queryset, many=True)
        return Response(serializer.data)
