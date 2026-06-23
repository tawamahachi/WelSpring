from django.urls import path
from . import views

# URL patterns for frontend app
urlpatterns = [
    # Design Showcase (temporary)
    path('design-showcase/', views.design_showcase, name='design_showcase'),

    # Dashboard
    path('', views.dashboard_view, name='dashboard'),

    # Accounts
    path('accounts/login/', views.login_view, name='login'),
    path('accounts/logout/', views.logout_view, name='logout'),
    path('accounts/change-password/', views.change_password_view, name='change_password'),

    # Patients
    path('patients/', views.patient_list, name='patient_list'),
    path('patients/new/', views.patient_create, name='patient_create'),
    path('patients/search/', views.patient_search, name='patient_search'),
    path('patients/<uuid:patient_id>/', views.patient_detail, name='patient_detail'),

    # Appointments
    path('appointments/', views.appointment_list, name='appointment_list'),
    path('appointments/new/', views.appointment_create, name='appointment_create'),
    path('appointments/queue/', views.queue_display, name='queue_display'),

    # EMR
    path('emr/', views.visit_list, name='visit_list'),
    path('emr/new/', views.visit_create, name='visit_create'),
    path('emr/new/<uuid:patient_id>/', views.visit_create, name='visit_create_for_patient'),
    path('emr/<uuid:visit_id>/', views.visit_detail, name='visit_detail'),

    # Billing
    path('billing/', views.bill_list, name='bill_list'),
    path('billing/new/', views.bill_create, name='bill_create'),
    path('billing/<uuid:bill_id>/', views.bill_detail, name='bill_detail'),
    path('billing/<uuid:bill_id>/payment/', views.payment_create, name='payment_create'),

    # Inventory
    path('inventory/', views.inventory_item_list, name='item_list'),
    path('inventory/batches/', views.inventory_batches, name='inventory_batches'),
    path('inventory/movements/', views.inventory_movements, name='inventory_movements'),
    path('inventory/purchase-orders/', views.purchase_order_list, name='purchase_order_list'),
    path('inventory/purchase-orders/new/', views.purchase_order_create, name='purchase_order_create'),
    path('inventory/purchase-orders/<uuid:order_id>/', views.purchase_order_detail, name='purchase_order_detail'),

    # Services
    path('services/', views.service_menu, name='service_menu'),
    # Medical Examinations
    path('services/medical-examinations/', views.medical_examination_list, name='medical_examination_list'),
    path('services/medical-examinations/new/', views.medical_examination_create, name='medical_examination_create'),
    path('services/medical-examinations/<uuid:exam_id>/', views.medical_examination_detail, name='medical_examination_detail'),
    # Ultrasound
    path('services/ultrasound/', views.ultrasound_list, name='ultrasound_list'),
    path('services/ultrasound/new/', views.ultrasound_create, name='ultrasound_create'),
    path('services/ultrasound/<uuid:scan_id>/', views.ultrasound_detail, name='ultrasound_detail'),
    # Wound Care
    path('services/wound-care/', views.wound_care_list, name='wound_care_list'),
    path('services/wound-care/new/', views.wound_care_create, name='wound_care_create'),
    path('services/wound-care/<uuid:wound_id>/', views.wound_care_detail, name='wound_care_detail'),
    # Family Planning
    path('services/family-planning/', views.family_planning_list, name='family_planning_list'),
    path('services/family-planning/new/', views.family_planning_create, name='family_planning_create'),
    path('services/family-planning/<uuid:fp_id>/', views.family_planning_detail, name='family_planning_detail'),

    # Reports
    path('reports/', views.reports_home, name='reports_home'),
    path('reports/<str:report_type>/', views.report_viewer, name='report_viewer'),

    # Management & User Administration
    path('management/users/', views.user_list, name='user_list'),
    path('management/users/new/', views.user_create, name='user_create'),
    path('management/users/<uuid:user_id>/', views.user_detail, name='user_detail'),
    path('management/users/<uuid:user_id>/edit/', views.user_edit, name='user_edit'),
    path('management/audit-logs/', views.audit_log_list, name='audit_log_list'),
    path('management/login-history/', views.login_history_list, name='login_history_list'),
    path('management/permissions/', views.permissions_overview, name='permissions_overview'),
    path('management/permissions/edit/', views.permissions_editor, name='permissions_editor'),
]
