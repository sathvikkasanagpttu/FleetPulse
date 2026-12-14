from django.http import HttpResponse
from rest_framework import permissions
from rest_framework.response import Response
from rest_framework.views import APIView

from .services import build_dashboard_payload, generate_excel_report, generate_pdf_report


class DashboardAnalyticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        return Response(build_dashboard_payload())


class MonthlyReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        payload = build_dashboard_payload()
        return Response(
            {
                "summary": payload["kpis"],
                "monthly_expenditure": payload["monthly_expenditure"],
                "vehicle_metrics": payload["vehicle_metrics"],
                "driver_comparison": payload["driver_comparison"],
                "high_risk_vehicles": payload["high_risk_vehicles"],
            }
        )


class ExportExcelReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        content = generate_excel_report()
        resp = HttpResponse(
            content,
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        resp["Content-Disposition"] = 'attachment; filename="FleetPulse_Report.xlsx"'
        return resp


class ExportPDFReportView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        content = generate_pdf_report()
        resp = HttpResponse(content, content_type="application/pdf")
        resp["Content-Disposition"] = 'attachment; filename="FleetPulse_Report.pdf"'
        return resp
