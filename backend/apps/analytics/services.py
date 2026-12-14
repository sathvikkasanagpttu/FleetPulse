"""Aggregated fleet analytics and Excel/PDF report generation services."""
import io
from datetime import date

from django.db.models import Avg, Count, Sum
from django.db.models.functions import TruncMonth
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from apps.accounts.models import CompanySettings
from apps.drivers.models import Driver
from apps.fuel.models import FuelRecord
from apps.maintenance.models import MaintenancePrediction, MaintenanceRecord
from apps.tracking.models import TrackingAlert
from apps.trips.models import Trip
from apps.vehicles.models import Vehicle


def build_dashboard_payload() -> dict:
    settings_obj = CompanySettings.get_solo()
    vehicles_qs = Vehicle.objects.all()
    drivers_qs = Driver.objects.all()
    trips_qs = Trip.objects.all()
    fuel_qs = FuelRecord.objects.all()
    maint_qs = MaintenanceRecord.objects.all()

    total_vehicles = vehicles_qs.count()
    active_vehicles = vehicles_qs.filter(status=Vehicle.Status.ACTIVE).count()
    idle_vehicles = vehicles_qs.filter(status=Vehicle.Status.IDLE).count()
    maint_vehicles = vehicles_qs.filter(status=Vehicle.Status.UNDER_MAINTENANCE).count()
    offline_vehicles = vehicles_qs.filter(status=Vehicle.Status.INACTIVE).count()

    available_drivers = drivers_qs.filter(status=Driver.Status.AVAILABLE).count()
    total_drivers = drivers_qs.count()

    total_km = round(vehicles_qs.aggregate(total=Sum("total_distance_km"))["total"] or 0.0, 1)
    fuel_agg = fuel_qs.aggregate(
        total_cost=Sum("total_cost"),
        total_litres=Sum("litres"),
        total_dist=Sum("distance_since_last_km"),
        avg_mileage=Avg("calculated_mileage_kmpl"),
    )
    total_fuel_cost = round(fuel_agg["total_cost"] or 0.0, 2)
    total_fuel_litres = round(fuel_agg["total_litres"] or 0.0, 1)
    fuel_dist = fuel_agg["total_dist"] or 0.0
    avg_mileage = (
        round(fuel_dist / total_fuel_litres, 2)
        if total_fuel_litres > 0 and fuel_dist > 0
        else round(fuel_agg["avg_mileage"] or 0.0, 2)
    )

    total_maint_cost = round(maint_qs.aggregate(total=Sum("cost"))["total"] or 0.0, 2)
    completed_deliveries = trips_qs.filter(status=Trip.Status.COMPLETED).count()
    total_trips = trips_qs.count()
    on_time_completed = trips_qs.filter(status=Trip.Status.COMPLETED, on_time=True).count()
    delivery_completion_rate = round(
        (completed_deliveries / total_trips) * 100.0, 1
    ) if total_trips else 100.0
    on_time_rate = round(
        (on_time_completed / completed_deliveries) * 100.0, 1
    ) if completed_deliveries else 100.0

    open_alerts = TrackingAlert.objects.filter(is_resolved=False).count()
    critical_alerts = TrackingAlert.objects.filter(
        is_resolved=False, severity=TrackingAlert.Severity.CRITICAL
    ).count()

    # Monthly trends combining fuel & maintenance
    fuel_monthly = {
        m["month"].strftime("%Y-%m"): {
            "label": m["month"].strftime("%b %Y"),
            "fuel_cost": round(m["cost"] or 0.0, 2),
            "fuel_litres": round(m["litres"] or 0.0, 1),
        }
        for m in fuel_qs.annotate(month=TruncMonth("filled_at"))
        .values("month")
        .annotate(cost=Sum("total_cost"), litres=Sum("litres"))
        .order_by("month")
        if m["month"]
    }
    maint_monthly = {
        m["month"].strftime("%Y-%m"): {
            "label": m["month"].strftime("%b %Y"),
            "maint_cost": round(m["cost"] or 0.0, 2),
        }
        for m in maint_qs.annotate(month=TruncMonth("service_date"))
        .values("month")
        .annotate(cost=Sum("cost"))
        .order_by("month")
        if m["month"]
    }
    all_months = sorted(set(fuel_monthly.keys()) | set(maint_monthly.keys()))
    monthly_expenditure = []
    for ym in all_months:
        f = fuel_monthly.get(ym, {})
        m = maint_monthly.get(ym, {})
        monthly_expenditure.append(
            {
                "month": f.get("label") or m.get("label") or ym,
                "fuel_cost": f.get("fuel_cost", 0.0),
                "fuel_litres": f.get("fuel_litres", 0.0),
                "maintenance_cost": m.get("maint_cost", 0.0),
                "total_cost": round(f.get("fuel_cost", 0.0) + m.get("maint_cost", 0.0), 2),
            }
        )

    # Distance & Utilization by vehicle
    vehicle_metrics = []
    for v in vehicles_qs.order_by("-total_distance_km")[:10]:
        v_trips = v.trips.count()
        v_fuel = round(v.fuel_records.aggregate(s=Sum("total_cost"))["s"] or 0.0, 2)
        v_maint = round(v.maintenance_records.aggregate(s=Sum("cost"))["s"] or 0.0, 2)
        latest_pred = v.maintenance_predictions.order_by("-predicted_at").first()
        vehicle_metrics.append(
            {
                "vehicle_code": v.vehicle_code,
                "model_name": v.model_name,
                "status": v.status,
                "total_distance_km": v.total_distance_km,
                "trip_count": v_trips,
                "fuel_cost": v_fuel,
                "maintenance_cost": v_maint,
                "engine_temp_c": v.engine_temp_c,
                "risk_level": latest_pred.risk_level if latest_pred else "LOW",
                "risk_score": latest_pred.risk_score if latest_pred else 15.0,
            }
        )

    # Driver comparison
    driver_comparison = [
        {
            "driver_code": d.driver_code,
            "full_name": d.full_name,
            "performance_score": d.performance_score,
            "completed_trips": d.completed_trips,
            "on_time_pct": d.on_time_delivery_pct,
            "fuel_efficiency_kmpl": d.fuel_efficiency_kmpl,
            "speed_violations": d.speed_violations,
        }
        for d in drivers_qs.order_by("-performance_score")[:8]
    ]

    # Latest maintenance risk breakdown
    risk_counts = {"LOW": 0, "MEDIUM": 0, "HIGH": 0}
    high_risk_vehicles = []
    for v in vehicles_qs:
        pred = v.maintenance_predictions.order_by("-predicted_at").first()
        lvl = pred.risk_level if pred else "LOW"
        risk_counts[lvl] = risk_counts.get(lvl, 0) + 1
        if pred and pred.risk_level in ("HIGH", "MEDIUM"):
            high_risk_vehicles.append(
                {
                    "vehicle_code": v.vehicle_code,
                    "registration_number": v.registration_number,
                    "model_name": v.model_name,
                    "risk_level": pred.risk_level,
                    "risk_score": pred.risk_score,
                    "recommendation": pred.recommendation,
                }
            )

    return {
        "currency_symbol": settings_obj.currency_symbol,
        "kpis": {
            "total_vehicles": total_vehicles,
            "active_vehicles": active_vehicles,
            "idle_vehicles": idle_vehicles,
            "maintenance_vehicles": maint_vehicles,
            "offline_vehicles": offline_vehicles,
            "available_drivers": available_drivers,
            "total_drivers": total_drivers,
            "total_km_travelled": total_km,
            "total_fuel_expenditure": total_fuel_cost,
            "total_fuel_litres": total_fuel_litres,
            "average_fuel_efficiency": avg_mileage,
            "maintenance_expenses": total_maint_cost,
            "completed_deliveries": completed_deliveries,
            "total_trips": total_trips,
            "delivery_completion_rate": delivery_completion_rate,
            "on_time_rate": on_time_rate,
            "open_alerts": open_alerts,
            "critical_alerts": critical_alerts,
        },
        "vehicle_utilization": [
            {"name": "Active", "value": active_vehicles, "color": "#10b981"},
            {"name": "Idle", "value": idle_vehicles, "color": "#06b6d4"},
            {"name": "Maintenance", "value": maint_vehicles, "color": "#f59e0b"},
            {"name": "Inactive", "value": offline_vehicles, "color": "#64748b"},
        ],
        "maintenance_risk_summary": risk_counts,
        "high_risk_vehicles": sorted(high_risk_vehicles, key=lambda x: x["risk_score"], reverse=True),
        "monthly_expenditure": monthly_expenditure,
        "vehicle_metrics": vehicle_metrics,
        "driver_comparison": driver_comparison,
    }


def generate_excel_report() -> bytes:
    payload = build_dashboard_payload()
    wb = Workbook()

    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    # Sheet 1: Executive Summary
    ws = wb.active
    ws.title = "Executive Summary"
    ws.append(["FleetPulse Operational & Financial Report", f"Generated: {date.today().isoformat()}"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([])
    ws.append(["KPI Metric", "Value"])
    for cell in ws[3]:
        cell.fill = header_fill
        cell.font = header_font
    for k, v in payload["kpis"].items():
        ws.append([k.replace("_", " ").title(), v])
    ws.column_dimensions["A"].width = 34
    ws.column_dimensions["B"].width = 22

    # Sheet 2: Vehicles
    ws_v = wb.create_sheet("Vehicles")
    v_headers = [
        "Vehicle ID",
        "Registration",
        "Type",
        "Model",
        "Fuel Type",
        "Status",
        "Driver",
        "Total Distance (km)",
        "Engine Temp (°C)",
        "Battery (%)",
    ]
    ws_v.append(v_headers)
    for cell in ws_v[1]:
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    for v in Vehicle.objects.select_related("current_driver").all():
        ws_v.append(
            [
                v.vehicle_code,
                v.registration_number,
                v.get_vehicle_type_display(),
                f"{v.manufacturer} {v.model_name}",
                v.get_fuel_type_display(),
                v.get_status_display(),
                v.current_driver.full_name if v.current_driver else "Unassigned",
                v.total_distance_km,
                v.engine_temp_c,
                v.battery_health_pct,
            ]
        )
    for col in ws_v.columns:
        ws_v.column_dimensions[col[0].column_letter].width = 18

    # Sheet 3: Drivers
    ws_d = wb.create_sheet("Drivers")
    d_headers = [
        "Driver Code",
        "Full Name",
        "Licence No",
        "Status",
        "Completed Trips",
        "Distance (km)",
        "Fuel Eff (km/l)",
        "On-Time (%)",
        "Speed Violations",
        "Score",
    ]
    ws_d.append(d_headers)
    for cell in ws_d[1]:
        cell.fill = header_fill
        cell.font = header_font
    for d in Driver.objects.all():
        ws_d.append(
            [
                d.driver_code,
                d.full_name,
                d.licence_number,
                d.get_status_display(),
                d.completed_trips,
                d.total_distance_km,
                d.fuel_efficiency_kmpl,
                d.on_time_delivery_pct,
                d.speed_violations,
                d.performance_score,
            ]
        )
    for col in ws_d.columns:
        ws_d.column_dimensions[col[0].column_letter].width = 17

    # Sheet 4: Fuel Records
    ws_f = wb.create_sheet("Fuel Analytics")
    f_headers = ["Date", "Vehicle", "Litres", "Price/L", "Total Cost", "Distance (km)", "Mileage (km/l)", "Cost/km", "Anomaly"]
    ws_f.append(f_headers)
    for cell in ws_f[1]:
        cell.fill = header_fill
        cell.font = header_font
    for f in FuelRecord.objects.select_related("vehicle").all()[:200]:
        ws_f.append(
            [
                f.filled_at.strftime("%Y-%m-%d"),
                f.vehicle.vehicle_code,
                f.litres,
                f.price_per_litre,
                f.total_cost,
                f.distance_since_last_km,
                f.calculated_mileage_kmpl,
                f.cost_per_km,
                "YES" if f.is_anomaly else "NO",
            ]
        )
    for col in ws_f.columns:
        ws_f.column_dimensions[col[0].column_letter].width = 16

    # Sheet 5: Maintenance & AI Risk
    ws_m = wb.create_sheet("Maintenance & AI Risk")
    ws_m.append(["Vehicle", "Risk Level", "Risk Score", "Confidence (%)", "Recommendation", "Predicted At"])
    for cell in ws_m[1]:
        cell.fill = header_fill
        cell.font = header_font
    for v in Vehicle.objects.all():
        p = v.maintenance_predictions.order_by("-predicted_at").first()
        if p:
            ws_m.append(
                [
                    v.vehicle_code,
                    p.risk_level,
                    p.risk_score,
                    p.confidence,
                    p.recommendation,
                    p.predicted_at.strftime("%Y-%m-%d %H:%M"),
                ]
            )
    for col in ws_m.columns:
        ws_m.column_dimensions[col[0].column_letter].width = 24

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def generate_pdf_report() -> bytes:
    payload = build_dashboard_payload()
    kpis = payload["kpis"]
    curr = payload["currency_symbol"]

    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, title="FleetPulse Executive Report")
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph("FleetPulse — Executive Fleet Operations Report", styles["Title"]))
    elements.append(Paragraph(f"Report Date: {date.today().isoformat()}", styles["Normal"]))
    elements.append(Spacer(1, 14))

    elements.append(Paragraph("1. Fleet Performance KPIs", styles["Heading2"]))
    kpi_rows = [
        ["Metric", "Value", "Metric", "Value"],
        ["Total Vehicles", str(kpis["total_vehicles"]), "Active Vehicles", str(kpis["active_vehicles"])],
        ["Available Drivers", str(kpis["available_drivers"]), "Total Distance", f"{kpis['total_km_travelled']:,.1f} km"],
        ["Fuel Expenditure", f"{curr}{kpis['total_fuel_expenditure']:,.2f}", "Avg Fuel Efficiency", f"{kpis['average_fuel_efficiency']} km/l"],
        ["Maintenance Expenses", f"{curr}{kpis['maintenance_expenses']:,.2f}", "Completed Deliveries", f"{kpis['completed_deliveries']} ({kpis['delivery_completion_rate']}%)"],
    ]
    t1 = Table(kpi_rows, colWidths=[125, 115, 130, 115])
    t1.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(t1)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("2. Vehicle Utilization & Cost Breakdown", styles["Heading2"]))
    veh_rows = [["Vehicle", "Model", "Status", "Distance (km)", "Fuel Cost", "Maint. Cost", "AI Risk"]]
    for vm in payload["vehicle_metrics"]:
        veh_rows.append(
            [
                vm["vehicle_code"],
                vm["model_name"][:18],
                vm["status"],
                f"{vm['total_distance_km']:,.0f}",
                f"{curr}{vm['fuel_cost']:,.0f}",
                f"{curr}{vm['maintenance_cost']:,.0f}",
                f"{vm['risk_level']} ({vm['risk_score']})",
            ]
        )
    t2 = Table(veh_rows, colWidths=[62, 95, 78, 70, 62, 62, 66])
    t2.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t2)
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("3. Top Driver Performance", styles["Heading2"]))
    drv_rows = [["Driver", "Name", "Trips", "On-Time %", "Mileage", "Violations", "Score"]]
    for dc in payload["driver_comparison"]:
        drv_rows.append(
            [
                dc["driver_code"],
                dc["full_name"][:20],
                str(dc["completed_trips"]),
                f"{dc['on_time_pct']}%",
                f"{dc['fuel_efficiency_kmpl']} km/l",
                str(dc["speed_violations"]),
                str(dc["performance_score"]),
            ]
        )
    t3 = Table(drv_rows, colWidths=[65, 115, 45, 65, 70, 65, 55])
    t3.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    elements.append(t3)

    doc.build(elements)
    return buf.getvalue()
