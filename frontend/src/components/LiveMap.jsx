import React, { useEffect, useRef } from "react";
import L from "leaflet";

const STATUS_COLORS = {
  ACTIVE: "#10b981",
  IDLE: "#06b6d4",
  UNDER_MAINTENANCE: "#f59e0b",
  INACTIVE: "#64748b",
};

export default function LiveMap({
  vehicles = [],
  trails = {},
  geofences = [],
  routePolylines = [],
  stops = [],
  selectedVehicleId = null,
  onSelectVehicle = null,
  height = "460px",
  center = [17.385, 78.4867],
  zoom = 11,
}) {
  const containerRef = useRef(null);
  const mapRef = useRef(null);
  const layersRef = useRef({
    markers: {},
    trails: {},
    geofences: null,
    routes: null,
    stops: null,
  });

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      center,
      zoom,
      zoomControl: true,
    });

    const tileUrl =
      import.meta.env.VITE_MAP_TILE_URL || "https://tile.openstreetmap.org/{z}/{x}/{y}.png";
    const tileAttr =
      import.meta.env.VITE_MAP_ATTRIBUTION || "&copy; OpenStreetMap contributors";
    const osmTiles = L.tileLayer(tileUrl, {
      attribution: tileAttr,
      maxZoom: 19,
    });
    osmTiles.addTo(map);

    layersRef.current.geofences = L.layerGroup().addTo(map);
    layersRef.current.routes = L.layerGroup().addTo(map);
    layersRef.current.stops = L.layerGroup().addTo(map);

    mapRef.current = map;

    return () => {
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Update vehicle markers & trails
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const seenIds = new Set();

    vehicles.forEach((v) => {
      if (v.latitude == null || v.longitude == null) return;
      seenIds.add(v.id);
      const color = STATUS_COLORS[v.status] || "#06b6d4";
      const isSelected = selectedVehicleId === v.id;
      const heading = v.heading || 0;

      const iconHtml = `
        <div style="position:relative;display:flex;flex-direction:column;align-items:center;">
          <div class="${v.status === "ACTIVE" ? "fleet-marker-pulse" : ""}" style="
            width:${isSelected ? 36 : 30}px;
            height:${isSelected ? 36 : 30}px;
            border-radius:9999px;
            background:#0b1220;
            border:2.5px solid ${color};
            display:flex;
            align-items:center;
            justify-content:center;
            box-shadow:0 4px 14px rgba(0,0,0,0.6);
            transform:rotate(${heading}deg);
          ">
            <svg width="15" height="15" viewBox="0 0 24 24" fill="${color}">
              <path d="M12 2L4.5 20.29l.71.71L12 18l6.79 3 .71-.71z"/>
            </svg>
          </div>
          <div style="
            margin-top:3px;
            padding:1px 6px;
            border-radius:6px;
            background:rgba(11,18,32,0.92);
            border:1px solid ${color};
            color:#f8fafc;
            font-size:10px;
            font-weight:700;
            white-space:nowrap;
          ">
            ${v.vehicle_code} · ${Math.round(v.speed_kmh || 0)} km/h
          </div>
        </div>
      `;

      const icon = L.divIcon({
        html: iconHtml,
        className: "",
        iconSize: [90, 52],
        iconAnchor: [15, 15],
      });

      const popupHtml = `
        <div style="min-width:190px;font-size:12px;line-height:1.5;">
          <div style="font-weight:700;font-size:13px;color:#38bdf8;">${v.vehicle_code} (${v.registration_number || ""})</div>
          <div style="color:#94a3b8;margin-bottom:4px;">${v.model_name || ""}</div>
          <div><b>Status:</b> ${v.status}</div>
          <div><b>Driver:</b> ${v.driver_name || "Unassigned"}</div>
          <div><b>Speed:</b> ${v.speed_kmh ?? 0} km/h</div>
          <div><b>Engine Temp:</b> ${v.engine_temp_c ?? "-"} °C</div>
          <div><b>Fuel Tank:</b> ${v.tank_level_pct ?? "-"}%</div>
        </div>
      `;

      if (layersRef.current.markers[v.id]) {
        const marker = layersRef.current.markers[v.id];
        marker.setLatLng([v.latitude, v.longitude]);
        marker.setIcon(icon);
        marker.setPopupContent(popupHtml);
      } else {
        const marker = L.marker([v.latitude, v.longitude], { icon }).addTo(map);
        marker.bindPopup(popupHtml);
        marker.on("click", () => {
          if (onSelectVehicle) onSelectVehicle(v);
        });
        layersRef.current.markers[v.id] = marker;
      }

      // Update live breadcrumb trail
      const pts = trails[v.id] || [];
      if (pts.length >= 2) {
        if (layersRef.current.trails[v.id]) {
          layersRef.current.trails[v.id].setLatLngs(pts);
        } else {
          layersRef.current.trails[v.id] = L.polyline(pts, {
            color,
            weight: 3,
            opacity: 0.75,
            dashArray: "5 5",
          }).addTo(map);
        }
      }
    });

    // Clean removed markers
    Object.keys(layersRef.current.markers).forEach((id) => {
      if (!seenIds.has(Number(id))) {
        layersRef.current.markers[id].remove();
        delete layersRef.current.markers[id];
      }
    });
  }, [vehicles, trails, selectedVehicleId]);

  // Pan to selected vehicle
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !selectedVehicleId) return;
    const v = vehicles.find((x) => x.id === selectedVehicleId);
    if (v && v.latitude != null && v.longitude != null) {
      map.flyTo([v.latitude, v.longitude], 13, { duration: 0.7 });
    }
  }, [selectedVehicleId]);

  // Geofences
  useEffect(() => {
    const group = layersRef.current.geofences;
    if (!group) return;
    group.clearLayers();
    geofences.forEach((gf) => {
      const color = gf.zone_type === "RESTRICTED" ? "#f43f5e" : gf.zone_type === "DEPOT" ? "#3b82f6" : "#10b981";
      L.circle([gf.center_lat, gf.center_lng], {
        radius: gf.radius_meters,
        color,
        fillColor: color,
        fillOpacity: 0.1,
        weight: 1.5,
      })
        .bindPopup(`<b>${gf.name}</b><br/>Zone: ${gf.zone_type} (${gf.radius_meters}m)`)
        .addTo(group);
    });
  }, [geofences]);

  // Route polylines (active trips or route optimization)
  useEffect(() => {
    const group = layersRef.current.routes;
    if (!group) return;
    group.clearLayers();
    routePolylines.forEach((rp) => {
      if (!rp.coords || rp.coords.length < 2) return;
      L.polyline(rp.coords, {
        color: rp.color || "#38bdf8",
        weight: rp.weight || 4,
        opacity: rp.opacity ?? 0.85,
        dashArray: rp.dashArray || null,
      }).addTo(group);
    });
  }, [routePolylines]);

  // Numbered route stops
  useEffect(() => {
    const group = layersRef.current.stops;
    const map = mapRef.current;
    if (!group || !map) return;
    group.clearLayers();
    if (stops.length === 0) return;

    const bounds = [];
    stops.forEach((s, idx) => {
      if (s.latitude == null || s.longitude == null) return;
      bounds.push([s.latitude, s.longitude]);
      const bg = s.kind === "origin" ? "#10b981" : s.kind === "destination" ? "#f43f5e" : "#3b82f6";
      const label = s.kind === "origin" ? "S" : s.kind === "destination" ? "E" : String(s.stop_order || idx + 1);
      const icon = L.divIcon({
        html: `<div style="width:26px;height:26px;border-radius:9999px;background:${bg};color:white;font-weight:700;font-size:12px;display:flex;align-items:center;justify-content:center;border:2px solid #0b1220;box-shadow:0 3px 10px rgba(0,0,0,0.5);">${label}</div>`,
        className: "",
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      });
      L.marker([s.latitude, s.longitude], { icon })
        .bindPopup(`<b>${s.location_name}</b>`)
        .addTo(group);
    });
    if (bounds.length >= 2) {
      map.fitBounds(bounds, { padding: [36, 36] });
    }
  }, [stops]);

  return (
    <div
      ref={containerRef}
      style={{ height, width: "100%" }}
      className={`rounded-xl overflow-hidden border border-navy-700/80 z-0 ${
        import.meta.env.VITE_MAP_TILE_URL ? "" : "dark-map-tiles"
      }`}
    />
  );
}
