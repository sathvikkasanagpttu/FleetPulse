from django.db.models import Avg, Sum
from django.db.models.functions import TruncMonth
from rest_framework import permissions, viewsets
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsOperationalContributor, log_audit

from .models import FuelRecord
from .serializers import FuelRecordSerializer


class FuelRecordViewSet(viewsets.ModelViewSet):
    queryset = FuelRecord.objects.select_related("vehicle", "driver", "trip").all()
    serializer_class = FuelRecordSerializer
    permission_classes = [IsOperationalContributor]
    filterset_fields = ["vehicle", "driver", "is_anomaly"]
    search_fields = ["vehicle__vehicle_code", "station_name", "anomaly_reason"]

    def perform_create(self, serializer):
        record = serializer.save()
        log_audit(
            self.request,
            "CREATE",
            "FuelRecord",
            record.id,
            {"vehicle": record.vehicle.vehicle_code, "litres": record.litres, "total_cost": record.total_cost},
        )


class FuelAnalyticsView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = FuelRecord.objects.select_related("vehicle").all()
        agg = qs.aggregate(
            total_litres=Sum("litres"),
            total_cost=Sum("total_cost"),
            total_distance=Sum("distance_since_last_km"),
            avg_mileage=Avg("calculated_mileage_kmpl"),
            avg_cost_per_km=Avg("cost_per_km"),
        )
        total_litres = round(agg["total_litres"] or 0.0, 2)
        total_cost = round(agg["total_cost"] or 0.0, 2)
        total_distance = round(agg["total_distance"] or 0.0, 2)
        weighted_mileage = round(total_distance / total_litres, 2) if total_litres > 0 else 0.0
        weighted_cost_km = round(total_cost / total_distance, 2) if total_distance > 0 else 0.0

        by_vehicle = list(
            qs.values("vehicle__id", "vehicle__vehicle_code", "vehicle__model_name", "vehicle__fuel_type")
            .annotate(
                total_litres=Sum("litres"),
                total_cost=Sum("total_cost"),
                total_distance=Sum("distance_since_last_km"),
                avg_mileage=Avg("calculated_mileage_kmpl"),
            )
            .order_by("-total_cost")
        )
        for row in by_vehicle:
            litres = row["total_litres"] or 0.0
            dist = row["total_distance"] or 0.0
            cost = row["total_cost"] or 0.0
            row["avg_mileage"] = round(dist / litres, 2) if litres > 0 else round(row["avg_mileage"] or 0.0, 2)
            row["cost_per_km"] = round(cost / dist, 2) if dist > 0 else 0.0
            row["total_litres"] = round(litres, 1)
            row["total_cost"] = round(cost, 2)
            row["total_distance"] = round(dist, 1)

        monthly_qs = (
            qs.annotate(month=TruncMonth("filled_at"))
            .values("month")
            .annotate(
                litres=Sum("litres"),
                cost=Sum("total_cost"),
                distance=Sum("distance_since_last_km"),
                avg_mileage=Avg("calculated_mileage_kmpl"),
            )
            .order_by("month")
        )
        monthly = [
            {
                "month": m["month"].strftime("%b %Y") if m["month"] else "Unknown",
                "litres": round(m["litres"] or 0.0, 1),
                "cost": round(m["cost"] or 0.0, 2),
                "distance": round(m["distance"] or 0.0, 1),
                "avg_mileage": round(m["avg_mileage"] or 0.0, 2),
            }
            for m in monthly_qs
        ]

        anomalies = FuelRecordSerializer(qs.filter(is_anomaly=True)[:15], many=True).data

        return Response(
            {
                "summary": {
                    "total_litres": total_litres,
                    "total_cost": total_cost,
                    "total_distance_km": total_distance,
                    "average_mileage_kmpl": weighted_mileage or round(agg["avg_mileage"] or 0.0, 2),
                    "cost_per_km": weighted_cost_km or round(agg["avg_cost_per_km"] or 0.0, 2),
                    "anomaly_count": qs.filter(is_anomaly=True).count(),
                },
                "by_vehicle": by_vehicle,
                "monthly_trends": monthly,
                "anomalies": anomalies,
            }
        )
