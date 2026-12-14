from django.urls import path

from .views import ExportExcelReportView, ExportPDFReportView, MonthlyReportView

urlpatterns = [
    path("monthly/", MonthlyReportView.as_view(), name="reports-monthly"),
    path("export/excel/", ExportExcelReportView.as_view(), name="reports-excel"),
    path("export/pdf/", ExportPDFReportView.as_view(), name="reports-pdf"),
]
