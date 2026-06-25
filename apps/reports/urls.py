from django.urls import path

from . import views

urlpatterns = [
    # Financial Reports
    path("revenue/", views.RevenueReportView.as_view(), name="report_revenue"),
    path("billing/", views.BillingReportView.as_view(), name="report_billing"),
    path(
        "outstanding/",
        views.OutstandingBalancesReportView.as_view(),
        name="report_outstanding",
    ),
    path(
        "daily_collection/",
        views.DailyCollectionReportView.as_view(),
        name="report_daily_collection",
    ),
    # Patient Reports
    path(
        "patient_registration/",
        views.PatientRegistrationReportView.as_view(),
        name="report_patient_registration",
    ),
    path(
        "patient_demographics/",
        views.PatientDemographicsReportView.as_view(),
        name="report_patient_demographics",
    ),
    path(
        "patient_visits/",
        views.PatientVisitsReportView.as_view(),
        name="report_patient_visits",
    ),
    # Appointment Reports
    path(
        "appointment_summary/",
        views.AppointmentSummaryReportView.as_view(),
        name="report_appointment_summary",
    ),
    path("no_shows/", views.NoShowsReportView.as_view(), name="report_no_shows"),
    # Inventory Reports
    path(
        "stock_levels/",
        views.StockLevelsReportView.as_view(),
        name="report_stock_levels",
    ),
    path("low_stock/", views.LowStockReportView.as_view(), name="report_low_stock"),
    # Service Reports
    path(
        "service_utilization/",
        views.ServiceUtilizationReportView.as_view(),
        name="report_service_utilization",
    ),
    # Other Reports
    path(
        "daily_summary/",
        views.DailySummaryReportView.as_view(),
        name="report_daily_summary",
    ),
    path(
        "provider_performance/",
        views.ProviderPerformanceReportView.as_view(),
        name="report_provider_performance",
    ),
    path(
        "chronic_patients/",
        views.ChronicPatientsReportView.as_view(),
        name="report_chronic_patients",
    ),
    path("wait_times/", views.WaitTimesReportView.as_view(), name="report_wait_times"),
    path(
        "operational_kpis/",
        views.OperationalKPIsReportView.as_view(),
        name="report_operational_kpis",
    ),
]
