from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.password_validation import validate_password
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.utils import timezone
from django.views.decorators.http import require_http_methods
from apps.accounts.models import LoginHistory, User
from welspring.utils import get_client_ip


def design_showcase(request):
    """Display the design showcase page for choosing a frontend theme"""
    return render(request, 'design_showcase.html')


@require_http_methods(["GET", "POST"])
def login_view(request):
    """Handle user login"""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')

        user_obj = User.objects.filter(username=username).first()

        # Check if the account is currently locked before attempting authentication
        if user_obj and user_obj.is_account_locked():
            messages.error(request, 'Account is temporarily locked due to too many failed attempts. Please try again later.')
            return render(request, 'auth/login.html')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            LoginHistory.objects.create(
                user=user,
                ip_address=get_client_ip(request),
                user_agent=request.META.get("HTTP_USER_AGENT", ""),
                success=True,
            )
            messages.success(request, f'Welcome back, {user.full_name}!')

            # Redirect to next or dashboard
            next_url = request.GET.get('next', 'dashboard')
            return redirect(next_url)
        else:
            if user_obj:
                user_obj.record_failed_login()
                LoginHistory.objects.create(
                    user=user_obj,
                    ip_address=get_client_ip(request),
                    user_agent=request.META.get("HTTP_USER_AGENT", ""),
                    success=False,
                    failure_reason="Invalid password",
                )
            messages.error(request, 'Invalid username or password')

    return render(request, 'auth/login.html')


@login_required
def logout_view(request):
    """Handle user logout"""
    logout(request)
    messages.success(request, 'You have been logged out successfully')
    return redirect('login')


@login_required
def change_password_view(request):
    """
    Let a logged-in user change their password.

    This is also the remediation path for an expired password: it is listed in
    PasswordExpiryMiddleware.EXEMPT_PATHS, so an expired user redirected here can
    actually set a new password instead of being stuck at the login screen.
    """
    if request.method == 'POST':
        old_password = request.POST.get('old_password', '')
        new_password = request.POST.get('new_password', '')
        confirm = request.POST.get('new_password_confirm', '')

        if not request.user.check_password(old_password):
            messages.error(request, 'Your current password is incorrect.')
        elif new_password != confirm:
            messages.error(request, 'New passwords do not match.')
        elif old_password == new_password:
            messages.error(request, 'Your new password must be different from your current password.')
        else:
            try:
                validate_password(new_password, request.user)
            except ValidationError as exc:
                for msg in exc.messages:
                    messages.error(request, msg)
            else:
                request.user.set_password(new_password)
                request.user.password_changed_at = timezone.now()
                request.user.save(update_fields=['password', 'password_changed_at'])
                update_session_auth_hash(request, request.user)  # keep the user logged in
                messages.success(request, 'Your password has been changed successfully.')
                return redirect('dashboard')

    return render(request, 'auth/change_password.html')


@login_required
def dashboard_view(request):
    """Main dashboard"""
    return render(request, 'dashboard/dashboard.html')


# ==================== PATIENTS ====================

@login_required
def patient_list(request):
    """List all patients"""
    return render(request, 'patients/patient_list.html')


@login_required
def patient_detail(request, patient_id):
    """Patient detail view"""
    return render(request, 'patients/patient_detail.html', {'patient_id': patient_id})


@login_required
def patient_create(request):
    """Create new patient"""
    return render(request, 'patients/patient_form.html')


@login_required
def patient_search(request):
    """Search patients"""
    return render(request, 'patients/patient_search.html')


# ==================== APPOINTMENTS ====================

@login_required
def appointment_list(request):
    """List appointments"""
    return render(request, 'appointments/appointment_list.html')


@login_required
def appointment_create(request):
    """Create new appointment"""
    return render(request, 'appointments/appointment_form.html')


@login_required
def queue_display(request):
    """Display current queue"""
    return render(request, 'appointments/queue_display.html')


# ==================== EMR ====================

@login_required
def visit_list(request):
    """List visits"""
    if request.user.role not in ['admin', 'doctor', 'nurse']:
        messages.error(request, 'You do not have permission to view medical records')
        return redirect('dashboard')
    return render(request, 'emr/visit_list.html')


@login_required
def visit_create(request, patient_id=None):
    """Create new visit"""
    if request.user.role not in ['admin', 'doctor', 'nurse']:
        messages.error(request, 'You do not have permission to create visits')
        return redirect('dashboard')
    return render(request, 'emr/visit_form.html', {'patient_id': patient_id})


@login_required
def visit_detail(request, visit_id):
    """View visit details"""
    if request.user.role not in ['admin', 'doctor', 'nurse']:
        messages.error(request, 'You do not have permission to view medical records')
        return redirect('dashboard')
    return render(request, 'emr/visit_detail.html', {'visit_id': visit_id})


# ==================== BILLING ====================

@login_required
def bill_list(request):
    """List bills"""
    return render(request, 'billing/bill_list.html')


@login_required
def bill_detail(request, bill_id):
    """View bill details"""
    return render(request, 'billing/bill_detail.html', {'bill_id': bill_id})


@login_required
def bill_create(request):
    """Create new bill"""
    return render(request, 'billing/bill_form.html')


@login_required
def payment_create(request, bill_id):
    """Record payment"""
    return render(request, 'billing/payment_form.html', {'bill_id': bill_id})


# ==================== INVENTORY ====================

@login_required
def inventory_item_list(request):
    """List inventory items"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to view inventory')
        return redirect('dashboard')
    return render(request, 'inventory/item_list.html')


@login_required
def inventory_batches(request):
    """View inventory batches for an item"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to view inventory')
        return redirect('dashboard')
    item_id = request.GET.get('item')
    return render(request, 'inventory/batches.html', {'item_id': item_id})


@login_required
def inventory_movements(request):
    """View inventory movements/history for an item"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to view inventory')
        return redirect('dashboard')
    item_id = request.GET.get('item')
    return render(request, 'inventory/movements.html', {'item_id': item_id})


@login_required
def purchase_order_list(request):
    """List purchase orders"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to view purchase orders')
        return redirect('dashboard')
    return render(request, 'inventory/purchase_order_list.html')


@login_required
def purchase_order_create(request):
    """Create new purchase order"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to create purchase orders')
        return redirect('dashboard')
    return render(request, 'inventory/purchase_order_create.html')


@login_required
def purchase_order_detail(request, order_id):
    """View purchase order details"""
    if request.user.role not in ['admin', 'pharmacist']:
        messages.error(request, 'You do not have permission to view purchase orders')
        return redirect('dashboard')
    return render(request, 'inventory/purchase_order_detail.html', {'order_id': order_id})


# ==================== SERVICES ====================

@login_required
def service_menu(request):
    """Services menu"""
    return render(request, 'services/service_menu.html')


# Medical Examinations
@login_required
def medical_examination_list(request):
    """List medical examinations"""
    return render(request, 'services/medical_examination_list.html')


@login_required
def medical_examination_create(request):
    """Create new medical examination"""
    patient_id = request.GET.get('patient')
    return render(request, 'services/medical_examination_form.html', {'patient_id': patient_id})


@login_required
def medical_examination_detail(request, exam_id):
    """View medical examination details"""
    return render(request, 'services/medical_examination_detail.html', {'exam_id': exam_id})


# Ultrasound
@login_required
def ultrasound_list(request):
    """List ultrasound scans"""
    return render(request, 'services/ultrasound_list.html')


@login_required
def ultrasound_create(request):
    """Create new ultrasound scan"""
    patient_id = request.GET.get('patient')
    return render(request, 'services/ultrasound_form.html', {'patient_id': patient_id})


@login_required
def ultrasound_detail(request, scan_id):
    """View ultrasound scan details"""
    return render(request, 'services/ultrasound_detail.html', {'scan_id': scan_id})


# Wound Care
@login_required
def wound_care_list(request):
    """List wound care services"""
    return render(request, 'services/wound_care_list.html')


@login_required
def wound_care_create(request):
    """Create new wound care record"""
    patient_id = request.GET.get('patient')
    return render(request, 'services/wound_care_form.html', {'patient_id': patient_id})


@login_required
def wound_care_detail(request, wound_id):
    """View wound care record details"""
    return render(request, 'services/wound_care_detail.html', {'wound_id': wound_id})


# Family Planning
@login_required
def family_planning_list(request):
    """List family planning services"""
    return render(request, 'services/family_planning_list.html')


@login_required
def family_planning_create(request):
    """Create new family planning record"""
    patient_id = request.GET.get('patient')
    return render(request, 'services/family_planning_form.html', {'patient_id': patient_id})


@login_required
def family_planning_detail(request, fp_id):
    """View family planning record details"""
    return render(request, 'services/family_planning_detail.html', {'fp_id': fp_id})


# ==================== REPORTS ====================

@login_required
def reports_home(request):
    """Reports home"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to view reports')
        return redirect('dashboard')
    return render(request, 'reports/reports_home.html')


@login_required
def report_viewer(request, report_type):
    """View specific report"""
    if request.user.role not in ['admin', 'doctor', 'nurse']:
        messages.error(request, 'You do not have permission to view reports')
        return redirect('dashboard')

    # Map report types to titles
    report_titles = {
        'revenue': ('Revenue Summary', 'Financial performance overview'),
        'billing': ('Billing & Payments', 'Payment transactions and billing status'),
        'outstanding': ('Outstanding Balances', 'Unpaid bills and outstanding amounts'),
        'daily_collection': ('Daily Collections', 'Daily payment collections'),
        'patient_registration': ('Patient Registration Trends', 'New patient registration statistics'),
        'patient_demographics': ('Patient Demographics', 'Patient population breakdown'),
        'patient_visits': ('Patient Visit History', 'Visit trends and patterns'),
        'appointment_summary': ('Appointment Summary', 'Appointment statistics and trends'),
        'no_shows': ('No-Shows & Cancellations', 'Missed and cancelled appointments'),
        'stock_levels': ('Stock Levels', 'Current inventory levels'),
        'low_stock': ('Low Stock Alert', 'Items requiring reorder'),
        'service_utilization': ('Service Utilization', 'Service usage statistics'),
        'daily_summary': ('Daily Summary', 'Daily operational overview'),
        'provider_performance': ('Provider Performance', 'Healthcare provider statistics'),
    }

    report_title, report_subtitle = report_titles.get(
        report_type,
        (report_type.replace('_', ' ').title(), 'Report details')
    )

    return render(request, 'reports/report_viewer.html', {
        'report_type': report_type,
        'report_title': report_title,
        'report_subtitle': report_subtitle
    })


# ==================== ADMIN & USER MANAGEMENT ====================

@login_required
def user_list(request):
    """List all users (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to access user management')
        return redirect('dashboard')
    return render(request, 'admin/user_list.html')


@login_required
def user_detail(request, user_id):
    """View user details"""
    if request.user.role != 'admin' and str(request.user.user_id) != str(user_id):
        messages.error(request, 'You do not have permission to view this user')
        return redirect('dashboard')
    return render(request, 'admin/user_detail.html', {'user_id': user_id})


@login_required
def user_create(request):
    """Create new user (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to create users')
        return redirect('dashboard')
    return render(request, 'admin/user_form.html', {'mode': 'create'})


@login_required
def user_edit(request, user_id):
    """Edit user (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to edit users')
        return redirect('dashboard')
    return render(request, 'admin/user_form.html', {'mode': 'edit', 'user_id': user_id})


@login_required
def audit_log_list(request):
    """View audit logs (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to view audit logs')
        return redirect('dashboard')
    return render(request, 'admin/audit_log_list.html')


@login_required
def login_history_list(request):
    """View login history (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to view login history')
        return redirect('dashboard')
    return render(request, 'admin/login_history_list.html')


@login_required
def permissions_overview(request):
    """View permissions overview (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to view permissions')
        return redirect('dashboard')
    return render(request, 'admin/permissions_overview.html')


@login_required
def permissions_editor(request):
    """Edit role permissions (admin only)"""
    if request.user.role != 'admin':
        messages.error(request, 'You do not have permission to edit permissions')
        return redirect('dashboard')
    return render(request, 'admin/permissions_editor.html')
