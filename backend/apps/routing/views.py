from datetime import timedelta

from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsManagerAdminOrReadOnly, log_audit
from apps.drivers.models import Driver
from apps.trips.models import RouteStop, Trip
from apps.vehicles.models import Vehicle

from .models import OptimizedRoute
from .optimizer import optimize_multi_stop_route
from .serializers import OptimizedRouteSerializer, RouteOptimizeInputSerializer


class RouteOptimizeView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = RouteOptimizeInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        vehicle = None
        capacity_kg = None
        if data.get("vehicle_id"):
            vehicle = Vehicle.objects.filter(pk=data["vehicle_id"]).first()
            if vehicle:
                capacity_kg = vehicle.capacity_kg

        result = optimize_multi_stop_route(
            origin=data["origin"],
            destination=data["destination"],
            stops=data["stops"],
            vehicle_capacity_kg=capacity_kg,
            use_osrm=data.get("use_osrm", False),
        )
        rec = result["recommended"]
        saved = OptimizedRoute.objects.create(
            vehicle=vehicle,
            created_by=request.user,
            name=data.get("name", "Optimized Route Plan"),
            origin_name=data["origin"]["location_name"],
            origin_lat=data["origin"]["latitude"],
            origin_lng=data["origin"]["longitude"],
            destination_name=data["destination"]["location_name"],
            destination_lat=data["destination"]["latitude"],
            destination_lng=data["destination"]["longitude"],
            stops_input=data["stops"],
            optimized_sequence=rec["ordered_stops"],
            total_distance_km=rec["total_distance_km"],
            estimated_duration_min=rec["estimated_duration_min"],
            distance_saved_km=rec["distance_saved_km"],
            fuel_saved_pct=rec["fuel_savings_pct"],
            routing_engine=rec["engine"],
            polyline=rec["polyline"],
            alternatives=result["alternatives"],
        )
        return Response(
            {
                "route_id": saved.id,
                **result,
            },
            status=status.HTTP_200_OK,
        )


class ConvertRouteToTripView(APIView):
    permission_classes = [IsManagerAdminOrReadOnly]

    def post(self, request):
        route_id = request.data.get("route_id")
        vehicle_id = request.data.get("vehicle_id")
        driver_id = request.data.get("driver_id")

        route_plan = OptimizedRoute.objects.filter(pk=route_id).first()
        if not route_plan:
            return Response({"detail": "Optimized route not found."}, status=status.HTTP_404_NOT_FOUND)

        vehicle = Vehicle.objects.filter(pk=vehicle_id).first() if vehicle_id else route_plan.vehicle
        if not vehicle:
            vehicle = Vehicle.objects.filter(status__in=["ACTIVE", "IDLE"]).first()
        driver = Driver.objects.filter(pk=driver_id).first() if driver_id else (vehicle.current_driver if vehicle else None)
        if not driver:
            driver = Driver.objects.filter(status="AVAILABLE").first()

        if not vehicle or not driver:
            return Response(
                {"detail": "An available vehicle and driver are required to dispatch a trip."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        now = timezone.now()
        trip_code = f"TRP-{now.strftime('%m%d%H%M%S')}"
        trip = Trip.objects.create(
            trip_code=trip_code,
            vehicle=vehicle,
            driver=driver,
            source_name=route_plan.origin_name,
            source_lat=route_plan.origin_lat,
            source_lng=route_plan.origin_lng,
            destination_name=route_plan.destination_name,
            destination_lat=route_plan.destination_lat,
            destination_lng=route_plan.destination_lng,
            planned_distance_km=route_plan.total_distance_km,
            estimated_duration_min=route_plan.estimated_duration_min,
            planned_fuel_liters=round(route_plan.total_distance_km / 5.2, 2),
            scheduled_start=now,
            scheduled_end=now + timedelta(minutes=route_plan.estimated_duration_min),
            route_polyline=route_plan.polyline,
            notes=f"Created from optimized route #{route_plan.id} ({route_plan.routing_engine})",
        )
        for s in route_plan.optimized_sequence:
            RouteStop.objects.create(
                trip=trip,
                location_name=s["location_name"],
                latitude=s["latitude"],
                longitude=s["longitude"],
                stop_order=s.get("stop_order", 1),
                priority=s.get("priority", 2),
                demand_kg=s.get("demand_kg", 400.0),
                time_window_start=s.get("time_window_start", ""),
                time_window_end=s.get("time_window_end", ""),
            )
        log_audit(request, "CREATE_TRIP_FROM_ROUTE", "Trip", trip.id, {"route_id": route_plan.id})
        return Response(
            {"trip_id": trip.id, "trip_code": trip.trip_code, "vehicle_code": vehicle.vehicle_code},
            status=status.HTTP_201_CREATED,
        )


class RouteHistoryView(generics.ListAPIView):
    queryset = OptimizedRoute.objects.select_related("vehicle").all()[:30]
    serializer_class = OptimizedRouteSerializer
    permission_classes = [permissions.IsAuthenticated]
