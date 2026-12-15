import React, { useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import { Circle, MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import {
  Activity,
  AlertTriangle,
  Check,
  Compass,
  Crosshair,
  Gauge,
  History,
  MapPin,
  Navigation,
  Pause,
  Play,
  Power,
  Radio,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  Square,
  StepForward,
  Thermometer,
  Truck,
  X,
} from "lucide-react";
import { useFleetSocket } from "../hooks/useFleetSocket";
import api from "../services/api";

const STATUS_META = {
  MOVING: { label: "Moving", color: "#10b981", pill: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35" },
  IDLE: { label: "Idle", color: "#f59e0b", pill: "bg-amber-500/15 text-amber-300 border-amber-500/35" },
  STOPPED: { label: "Stopped", color: "#f43f5e", pill: "bg-rose-500/15 text-rose-300 border-rose-500/35" },
  OFFLINE: { label: "Stopped", color: "#f43f5e", pill: "bg-rose-500/15 text-rose-300 border-rose-500/35" },
};

function getTelemetryStatus(v) {
  if (v.telemetry_status) return v.telemetry_status;
  if (v.status === "ACTIVE") return "MOVING";
  if (v.status === "IDLE") return "IDLE";
  return "STOPPED";
}

function createVehicleIcon(vehicle, isSelected, displayHeading) {
  const ts = getTelemetryStatus(vehicle);
  const meta = STATUS_META[ts] || STATUS_META.IDLE;
  const size = isSelected ? 38 : 32;
  const pulseStyle =
    ts === "MOVING"
      ? `box-shadow: 0 0 0 0 ${meta.color}88; animation: fp-pulse 1.8s infinite;`
      : "box-shadow: 0 4px 12px rgba(0,0,0,0.65);";

  return L.divIcon({
    className: "",
    iconSize: [110, 56],
    iconAnchor: [size / 2, size / 2],
    html: `
      <div style="display:flex;flex-direction:column;align-items:center;pointer-events:auto;">
        <div style="
          width:${size}px;
          height:${size}px;
          border-radius:9999px;
          background:#0B1120;
          border:2.5px solid ${meta.color};
          display:flex;
          align-items:center;
          justify-content:center;
          transform:rotate(${Math.round(displayHeading || 0)}deg);
          ${pulseStyle}
        ">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="${meta.color}">
            <path d="M12 2L4.5 20.29l.71.71L12 18l6.79 3 .71-.71z"/>
          </svg>
        </div>
        <div style="
          margin-top:3px;
          padding:1px 6px;
          border-radius:6px;
          background:rgba(11,17,32,0.94);
          border:1px solid ${isSelected ? "#38bdf8" : meta.color};
          color:#f8fafc;
          font-size:10px;
          font-weight:700;
          white-space:nowrap;
        ">
          ${vehicle.vehicle_code} · ${Math.round(vehicle.speed_kmh || 0)} km/h
        </div>
      </div>
    `,
  });
}

function SmoothVehicleMarker({ vehicle, isSelected, onSelect }) {
  const targetLat = vehicle.latitude;
  const targetLng = vehicle.longitude;
  const targetHeading = vehicle.heading || 0;

  const [pos, setPos] = useState([targetLat, targetLng]);
  const [heading, setHeading] = useState(targetHeading);
  const currentRef = useRef({ lat: targetLat, lng: targetLng, heading: targetHeading });
  const animRef = useRef(null);

  useEffect(() => {
    if (targetLat == null || targetLng == null) return;
    const startLat = currentRef.current.lat ?? targetLat;
    const startLng = currentRef.current.lng ?? targetLng;
    const startHdg = currentRef.current.heading ?? targetHeading;

    // Shortest-path angle delta
    let deltaHdg = ((targetHeading - startHdg + 540) % 360) - 180;
    const distSq = (targetLat - startLat) ** 2 + (targetLng - startLng) ** 2;

    if (distSq < 1e-12 && Math.abs(deltaHdg) < 0.5) {
      return;
    }

    // Snap immediately if jump is huge (> ~25km)
    if (distSq > 0.05) {
      currentRef.current = { lat: targetLat, lng: targetLng, heading: targetHeading };
      setPos([targetLat, targetLng]);
      setHeading(targetHeading);
      return;
    }

    const duration = 1200;
    const startTime = performance.now();

    const step = (now) => {
      const elapsed = now - startTime;
      const t = Math.min(1, elapsed / duration);
      // Ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3);
      const nextLat = startLat + (targetLat - startLat) * eased;
      const nextLng = startLng + (targetLng - startLng) * eased;
      const nextHdg = (startHdg + deltaHdg * eased + 360) % 360;

      currentRef.current = { lat: nextLat, lng: nextLng, heading: nextHdg };
      setPos([nextLat, nextLng]);
      setHeading(nextHdg);

      if (t < 1) {
        animRef.current = requestAnimationFrame(step);
      }
    };

    cancelAnimationFrame(animRef.current);
    animRef.current = requestAnimationFrame(step);
    return () => cancelAnimationFrame(animRef.current);
  }, [targetLat, targetLng, targetHeading]);

  if (pos[0] == null || pos[1] == null) return null;

  const ts = getTelemetryStatus(vehicle);
  const icon = createVehicleIcon(vehicle, isSelected, heading);

  return (
    <Marker
      position={pos}
      icon={icon}
      eventHandlers={{
        click: () => onSelect(vehicle),
      }}
    >
      <Popup>
        <div className="min-w-[195px] text-xs space-y-1">
          <div className="font-bold text-cyan-400 text-sm">
            {vehicle.vehicle_code} · {vehicle.registration_number}
          </div>
          <div className="text-slate-400">{vehicle.model_name}</div>
          <div><b>Status:</b> {ts}</div>
          <div><b>Driver:</b> {vehicle.driver_name || "Unassigned"}</div>
          <div><b>Speed:</b> {vehicle.speed_kmh ?? 0} km/h · <b>Heading:</b> {Math.round(heading)}°</div>
          <div><b>Ignition:</b> {vehicle.ignition_on !== false ? "ON" : "OFF"}</div>
          <div><b>Engine Temp:</b> {vehicle.engine_temp_c}°C</div>
        </div>
      </Popup>
    </Marker>
  );
}

function MapController({ flyTarget }) {
  const map = useMap();
  useEffect(() => {
    if (flyTarget && flyTarget.lat != null && flyTarget.lng != null) {
      map.flyTo([flyTarget.lat, flyTarget.lng], flyTarget.zoom || 13, { duration: 0.75 });
    }
  }, [flyTarget, map]);
  return null;
}

export default function LiveTracking() {
  const {
    vehicles,
    counts,
    alerts,
    geofences,
    trails,
    simulator,
    wsStatus,
    wsConnected,
    startSimulator,
    stopSimulator,
    stepSimulator,
    resolveAlert,
    refresh,
  } = useFleetSocket();

  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL"); // ALL | MOVING | IDLE | STOPPED
  const [selectedId, setSelectedId] = useState(null);
  const [flyTarget, setFlyTarget] = useState(null);
  const [tileMode, setTileMode] = useState("carto"); // "carto" (CartoDB Dark Matter) | "osm"

  // Trip History Replay state
  const [replayOpen, setReplayOpen] = useState(false);
  const [replayLoading, setReplayLoading] = useState(false);
  const [replayData, setReplayData] = useState(null); // { polyline: [[lat, lng, speed, ts]], trip, available_trips }
  const [replayTripId, setReplayTripId] = useState("");
  const [replayIdx, setReplayIdx] = useState(0);
  const [replayPlaying, setReplayPlaying] = useState(false);
  const [replaySpeed, setReplaySpeed] = useState(1);

  // Manual GPS Payload Modal
  const [showInjectModal, setShowInjectModal] = useState(false);
  const [gpsForm, setGpsForm] = useState({
    vehicle_id: "",
    lat: "17.4483",
    lng: "78.3915",
    speed: "88",
    heading: "90",
    ignition: true,
  });
  const [injectStatus, setInjectStatus] = useState("");

  const filteredVehicles = useMemo(() => {
    const q = search.trim().toLowerCase();
    return vehicles.filter((v) => {
      const ts = getTelemetryStatus(v);
      const matchesStatus =
        statusFilter === "ALL" ||
        (statusFilter === "STOPPED" ? ts === "STOPPED" || ts === "OFFLINE" : ts === statusFilter);
      const matchesQuery =
        !q ||
        v.vehicle_code.toLowerCase().includes(q) ||
        (v.registration_number || "").toLowerCase().includes(q) ||
        (v.driver_name || "").toLowerCase().includes(q);
      return matchesStatus && matchesQuery;
    });
  }, [vehicles, search, statusFilter]);

  const selectedVehicle = useMemo(
    () => vehicles.find((v) => v.id === selectedId) || null,
    [vehicles, selectedId]
  );

  const selectAndFly = (v) => {
    setSelectedId(v.id);
    if (v.latitude != null && v.longitude != null) {
      setFlyTarget({ lat: v.latitude, lng: v.longitude, zoom: 13, ts: Date.now() });
    }
  };

  const locateAlert = (alert) => {
    if (alert.latitude != null && alert.longitude != null) {
      setFlyTarget({ lat: alert.latitude, lng: alert.longitude, zoom: 14, ts: Date.now() });
    }
    if (alert.vehicle_id) {
      setSelectedId(alert.vehicle_id);
    }
  };

  const loadHistoryReplay = async (vehicleId, tripId = "") => {
    if (!vehicleId) return;
    setReplayLoading(true);
    setReplayPlaying(false);
    setReplayIdx(0);
    try {
      const url = tripId
        ? `/tracking/history/${vehicleId}/?trip_id=${tripId}`
        : `/tracking/history/${vehicleId}/`;
      const res = await api.get(url);
      setReplayData(res.data);
      if (res.data.trip?.id && !tripId) {
        setReplayTripId(String(res.data.trip.id));
      }
      if (res.data.polyline?.length > 0) {
        const first = res.data.polyline[0];
        setFlyTarget({ lat: first[0], lng: first[1], zoom: 12, ts: Date.now() });
      }
    } finally {
      setReplayLoading(false);
    }
  };

  const toggleReplayMode = () => {
    const nextOpen = !replayOpen;
    setReplayOpen(nextOpen);
    if (nextOpen) {
      const targetId = selectedId || vehicles[0]?.id;
      if (targetId) {
        setSelectedId(targetId);
        loadHistoryReplay(targetId);
      }
    } else {
      setReplayPlaying(false);
    }
  };

  // Playback scrubber timer
  useEffect(() => {
    if (!replayPlaying || !replayData?.polyline?.length) return;
    const total = replayData.polyline.length;
    const timer = setInterval(() => {
      setReplayIdx((prev) => {
        if (prev + 1 >= total) {
          setReplayPlaying(false);
          return prev;
        }
        return prev + 1;
      });
    }, Math.max(120, 700 / replaySpeed));
    return () => clearInterval(timer);
  }, [replayPlaying, replayData, replaySpeed]);

  const handleInjectGps = async (e) => {
    e.preventDefault();
    setInjectStatus("");
    try {
      const targetId = Number(gpsForm.vehicle_id || vehicles[0]?.id);
      const res = await api.post("/tracking/update/", {
        vehicle_id: targetId,
        lat: Number(gpsForm.lat),
        lng: Number(gpsForm.lng),
        speed: Number(gpsForm.speed),
        heading: Number(gpsForm.heading),
        ignition: gpsForm.ignition,
        is_simulated: false,
      });
      setInjectStatus(`Ingested! Alerts triggered: ${res.data.alerts_triggered?.length || 0}`);
      refresh();
    } catch (err) {
      setInjectStatus(err.response?.data?.detail || "Failed to send GPS packet.");
    }
  };

  const replayCoords = (replayData?.polyline || []).map((pt) => [pt[0], pt[1]]);
  const replayPoint = replayData?.polyline?.[replayIdx] || null;

  return (
    <div className="space-y-4 text-slate-100">
      {/* Top Header + Controls */}
      <div className="bg-[#0B1120] border border-slate-800 rounded-2xl p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <Radio className={`w-5 h-5 ${wsConnected ? "text-emerald-400 animate-pulse" : "text-amber-400"}`} />
            <h2 className="text-xl font-bold text-white tracking-tight">Live Fleet Tracking Command Center</h2>
            <span
              className={`px-2.5 py-0.5 rounded-full text-[11px] font-semibold border ${
                wsConnected
                  ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/35"
                  : "bg-amber-500/15 text-amber-300 border-amber-500/35"
              }`}
            >
              WS: {wsStatus}
            </span>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Redis live cache + Django Channels (`fleet_live`) · Tick #{simulator.tick_count || 0}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {simulator.running ? (
            <button
              onClick={stopSimulator}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-rose-500/20 text-rose-300 border border-rose-500/40 hover:bg-rose-500/30"
            >
              <Square className="w-3.5 h-3.5" /> Stop Simulator
            </button>
          ) : (
            <button
              onClick={() => startSimulator(2)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-emerald-500 text-slate-950 hover:bg-emerald-400"
            >
              <Play className="w-3.5 h-3.5" /> Start Live Stream
            </button>
          )}
          <button
            onClick={stepSimulator}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-[#111827] text-cyan-300 border border-slate-700 hover:bg-slate-800"
          >
            <StepForward className="w-3.5 h-3.5" /> Step Tick
          </button>
          <button
            onClick={toggleReplayMode}
            className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold border transition-colors ${
              replayOpen
                ? "bg-cyan-500 text-slate-950 border-cyan-400"
                : "bg-[#111827] text-slate-200 border-slate-700 hover:border-cyan-500/50"
            }`}
          >
            <History className="w-3.5 h-3.5" /> Trip History Replay
          </button>
          <button
            onClick={() => {
              setGpsForm((f) => ({ ...f, vehicle_id: String(selectedId || vehicles[0]?.id || "") }));
              setShowInjectModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-cyan-500/15 text-cyan-300 border border-cyan-500/35 hover:bg-cyan-500/25"
          >
            <Send className="w-3.5 h-3.5" /> Send GPS Ping
          </button>
          <button
            onClick={refresh}
            className="p-2 rounded-xl bg-[#111827] text-slate-300 border border-slate-700 hover:text-white"
            title="Refresh snapshot"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* 1. Top KPI Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="bg-[#111827] border border-emerald-500/30 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Moving Vehicles</p>
            <p className="text-2xl font-bold text-emerald-400 mt-1">{counts.moving}</p>
          </div>
          <div className="w-10 h-10 rounded-xl bg-emerald-500/15 flex items-center justify-center text-emerald-400">
            <Navigation className="w-5 h-5" />
          </div>
        </div>
        <div className="bg-[#111827] border border-amber-500/30 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Idle Vehicles</p>
            <p className="text-2xl font-bold text-amber-400 mt-1">{counts.idle}</p>
          </div>
          <div className="w-10 h-10 rounded-xl bg-amber-500/15 flex items-center justify-center text-amber-400">
            <Gauge className="w-5 h-5" />
          </div>
        </div>
        <div className="bg-[#111827] border border-rose-500/30 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Stopped / Offline</p>
            <p className="text-2xl font-bold text-rose-400 mt-1">{counts.stopped}</p>
          </div>
          <div className="w-10 h-10 rounded-xl bg-rose-500/15 flex items-center justify-center text-rose-400">
            <Power className="w-5 h-5" />
          </div>
        </div>
        <div className="bg-[#111827] border border-cyan-500/30 rounded-2xl p-4 flex items-center justify-between">
          <div>
            <p className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">Total Active Fleet</p>
            <p className="text-2xl font-bold text-cyan-400 mt-1">{counts.total}</p>
          </div>
          <div className="w-10 h-10 rounded-xl bg-cyan-500/15 flex items-center justify-center text-cyan-400">
            <Truck className="w-5 h-5" />
          </div>
        </div>
      </div>

      {/* Main 3-Column Command Center */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* 2. Left Sidebar: Search, Status Pills & Vehicle List */}
        <div className="xl:col-span-3 bg-[#0B1120] border border-slate-800 rounded-2xl p-3 flex flex-col max-h-[640px]">
          <div className="relative mb-2.5">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search ID, TS09..., Driver..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-xs text-white focus:outline-none focus:border-cyan-400"
            />
          </div>

          <div className="grid grid-cols-4 gap-1 mb-3">
            {[
              ["ALL", "All"],
              ["MOVING", "Moving"],
              ["IDLE", "Idle"],
              ["STOPPED", "Stopped"],
            ].map(([key, label]) => (
              <button
                key={key}
                onClick={() => setStatusFilter(key)}
                className={`py-1.5 rounded-lg text-[11px] font-semibold border transition-colors ${
                  statusFilter === key
                    ? "bg-cyan-500/20 text-cyan-300 border-cyan-500/50"
                    : "bg-[#111827] text-slate-400 border-slate-800 hover:text-slate-200"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="space-y-2 overflow-y-auto flex-1 pr-1">
            {filteredVehicles.map((v) => {
              const ts = getTelemetryStatus(v);
              const meta = STATUS_META[ts] || STATUS_META.IDLE;
              const isSelected = v.id === selectedId;

              return (
                <button
                  key={v.id}
                  onClick={() => selectAndFly(v)}
                  className={`w-full text-left p-3 rounded-xl border transition-all ${
                    isSelected
                      ? "bg-cyan-500/15 border-cyan-400/60"
                      : "bg-[#111827] border-slate-800 hover:border-slate-600"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-bold text-white">{v.vehicle_code}</span>
                    <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold border ${meta.pill}`}>
                      {meta.label} · {Math.round(v.speed_kmh || 0)} km/h
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1 truncate">
                    {v.registration_number} · {v.driver_name || "Unassigned"}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-300">
                    <span className="flex items-center gap-1">
                      <Compass className="w-3 h-3 text-cyan-400" /> {Math.round(v.heading || 0)}°
                    </span>
                    <span className="flex items-center gap-1">
                      <Thermometer className="w-3 h-3 text-amber-400" /> {v.engine_temp_c}°C
                    </span>
                    <span>Fuel: {v.tank_level_pct}%</span>
                  </div>
                </button>
              );
            })}
            {filteredVehicles.length === 0 && (
              <p className="text-xs text-slate-500 text-center py-8">No vehicles match filter.</p>
            )}
          </div>
        </div>

        {/* 3. Interactive Center Map (react-leaflet) + Telemetry Drawer + Replay Scrubber */}
        <div className="xl:col-span-6 bg-[#0B1120] border border-slate-800 rounded-2xl p-3 flex flex-col gap-3">
          <div className="flex items-center justify-between px-1 text-xs">
            <span className="text-slate-400 flex items-center gap-1.5">
              <MapPin className="w-3.5 h-3.5 text-emerald-400" />
              Hyderabad Telematics Grid ({vehicles.length} units)
            </span>
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => setTileMode("carto")}
                className={`px-2 py-1 rounded-lg border text-[11px] ${
                  tileMode === "carto"
                    ? "bg-cyan-500/20 text-cyan-300 border-cyan-500/40"
                    : "bg-[#111827] text-slate-400 border-slate-700"
                }`}
              >
                CartoDB Dark
              </button>
              <button
                onClick={() => setTileMode("osm")}
                className={`px-2 py-1 rounded-lg border text-[11px] ${
                  tileMode === "osm"
                    ? "bg-cyan-500/20 text-cyan-300 border-cyan-500/40"
                    : "bg-[#111827] text-slate-400 border-slate-700"
                }`}
              >
                OSM Dark
              </button>
            </div>
          </div>

          <div className={`h-[480px] rounded-xl overflow-hidden border border-slate-800 relative ${tileMode === "osm" ? "osm-dark-filter" : ""}`}>
            <MapContainer
              center={[17.385, 78.4867]}
              zoom={11}
              style={{ height: "100%", width: "100%", background: "#080f1d" }}
            >
              <MapController flyTarget={flyTarget} />
              {tileMode === "carto" ? (
                <TileLayer
                  url={
                    import.meta.env.VITE_MAP_TILE_URL ||
                    "https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png"
                  }
                  attribution={
                    import.meta.env.VITE_MAP_ATTRIBUTION ||
                    "&copy; OpenStreetMap &copy; CARTO"
                  }
                />
              ) : (
                <TileLayer
                  url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
                  attribution="&copy; OpenStreetMap contributors"
                />
              )}

              {/* Geofences */}
              {geofences.map((gf) => {
                const c = gf.zone_type === "RESTRICTED" ? "#f43f5e" : gf.zone_type === "DEPOT" ? "#3b82f6" : "#10b981";
                return (
                  <Circle
                    key={gf.id}
                    center={[gf.center_lat, gf.center_lng]}
                    radius={gf.radius_meters}
                    pathOptions={{ color: c, fillColor: c, fillOpacity: 0.1, weight: 1.5 }}
                  >
                    <Popup>
                      <div className="text-xs">
                        <b>{gf.name}</b>
                        <div>Zone: {gf.zone_type} ({gf.radius_meters}m)</div>
                      </div>
                    </Popup>
                  </Circle>
                );
              })}

              {/* Active Trip Planned Routes (highlighted when vehicle selected) */}
              {vehicles
                .filter((v) => v.active_trip_route && v.active_trip_route.length >= 2)
                .map((v) => (
                  <Polyline
                    key={`route-${v.id}`}
                    positions={v.active_trip_route}
                    pathOptions={{
                      color: v.id === selectedId ? "#10b981" : "#38bdf8",
                      weight: v.id === selectedId ? 4.5 : 2,
                      opacity: v.id === selectedId ? 0.92 : 0.35,
                    }}
                  />
                ))}

              {/* Live Breadcrumb Trails */}
              {Object.entries(trails).map(([vid, pts]) => {
                if (pts.length < 2) return null;
                return (
                  <Polyline
                    key={`trail-${vid}`}
                    positions={pts}
                    pathOptions={{
                      color: Number(vid) === selectedId ? "#22d3ee" : "#64748b",
                      weight: Number(vid) === selectedId ? 3 : 2,
                      dashArray: "4 4",
                      opacity: 0.75,
                    }}
                  />
                );
              })}

              {/* Smoothly Interpolated Live Vehicle Markers */}
              {vehicles.map((v) => (
                <SmoothVehicleMarker
                  key={v.id}
                  vehicle={v}
                  isSelected={v.id === selectedId}
                  onSelect={selectAndFly}
                />
              ))}

              {/* Trip History Replay Layer */}
              {replayOpen && replayCoords.length >= 2 && (
                <>
                  <Polyline
                    positions={replayCoords}
                    pathOptions={{ color: "#f59e0b", weight: 4.5, opacity: 0.9 }}
                  />
                  <Marker
                    position={replayCoords[0]}
                    icon={L.divIcon({
                      className: "",
                      iconSize: [24, 24],
                      iconAnchor: [12, 12],
                      html: `<div style="width:24px;height:24px;border-radius:9999px;background:#10b981;color:#0B1120;font-weight:800;font-size:11px;display:flex;align-items:center;justify-content:center;border:2px solid #0B1120;">S</div>`,
                    })}
                  />
                  <Marker
                    position={replayCoords[replayCoords.length - 1]}
                    icon={L.divIcon({
                      className: "",
                      iconSize: [24, 24],
                      iconAnchor: [12, 12],
                      html: `<div style="width:24px;height:24px;border-radius:9999px;background:#f43f5e;color:#fff;font-weight:800;font-size:11px;display:flex;align-items:center;justify-content:center;border:2px solid #0B1120;">E</div>`,
                    })}
                  />
                  {replayPoint && (
                    <Marker
                      position={[replayPoint[0], replayPoint[1]]}
                      icon={L.divIcon({
                        className: "",
                        iconSize: [28, 28],
                        iconAnchor: [14, 14],
                        html: `<div style="width:28px;height:28px;border-radius:9999px;background:#f59e0b;color:#0B1120;font-weight:800;font-size:11px;display:flex;align-items:center;justify-content:center;border:3px solid #fff;box-shadow:0 0 14px #f59e0b;">▶</div>`,
                      })}
                    />
                  )}
                </>
              )}
            </MapContainer>
          </div>

          {/* Trip History Replay Scrubber Bar */}
          {replayOpen && (
            <div className="p-3 rounded-xl bg-[#111827] border border-amber-500/35 space-y-2.5 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <History className="w-4 h-4 text-amber-400" />
                  <span className="font-bold text-white">Historical Trip Replay</span>
                  {replayData?.trip && (
                    <span className="text-amber-300">
                      ({replayData.trip.trip_code}: {replayData.trip.source_name} → {replayData.trip.destination_name})
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-2">
                  <select
                    value={selectedId || ""}
                    onChange={(e) => {
                      const vid = Number(e.target.value);
                      setSelectedId(vid);
                      setReplayTripId("");
                      loadHistoryReplay(vid);
                    }}
                    className="px-2 py-1 rounded-lg bg-[#0B1120] border border-slate-700 text-white"
                  >
                    {vehicles.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.vehicle_code} ({v.registration_number})
                      </option>
                    ))}
                  </select>
                  {replayData?.available_trips?.length > 0 && (
                    <select
                      value={replayTripId}
                      onChange={(e) => {
                        setReplayTripId(e.target.value);
                        loadHistoryReplay(selectedId || vehicles[0]?.id, e.target.value);
                      }}
                      className="px-2 py-1 rounded-lg bg-[#0B1120] border border-slate-700 text-white"
                    >
                      <option value="">All Recent GPS Points</option>
                      {replayData.available_trips.map((t) => (
                        <option key={t.id} value={t.id}>
                          {t.trip_code} ({t.status})
                        </option>
                      ))}
                    </select>
                  )}
                  <button onClick={() => setReplayOpen(false)} className="text-slate-400 hover:text-white">
                    <X className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {replayLoading ? (
                <p className="text-slate-400">Loading historical polyline...</p>
              ) : replayCoords.length >= 2 ? (
                <div className="flex flex-wrap items-center gap-3">
                  <button
                    onClick={() => setReplayPlaying((p) => !p)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-amber-500 text-slate-950 font-bold"
                  >
                    {replayPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                    {replayPlaying ? "Pause" : "Play"}
                  </button>
                  <button
                    onClick={() => {
                      setReplayPlaying(false);
                      setReplayIdx(0);
                    }}
                    className="p-1.5 rounded-lg bg-[#0B1120] border border-slate-700 text-slate-300"
                    title="Reset scrubber"
                  >
                    <RotateCcw className="w-3.5 h-3.5" />
                  </button>
                  <input
                    type="range"
                    min={0}
                    max={Math.max(0, replayCoords.length - 1)}
                    value={replayIdx}
                    onChange={(e) => {
                      setReplayPlaying(false);
                      setReplayIdx(Number(e.target.value));
                    }}
                    className="flex-1 accent-amber-400"
                  />
                  <select
                    value={replaySpeed}
                    onChange={(e) => setReplaySpeed(Number(e.target.value))}
                    className="px-2 py-1 rounded-lg bg-[#0B1120] border border-slate-700 text-slate-200"
                  >
                    <option value={1}>1x</option>
                    <option value={2}>2x</option>
                    <option value={4}>4x</option>
                  </select>
                  {replayPoint && (
                    <span className="text-slate-300 font-medium">
                      Pt {replayIdx + 1}/{replayCoords.length} · <b>{replayPoint[2]} km/h</b> ·{" "}
                      {new Date(replayPoint[3]).toLocaleTimeString()}
                    </span>
                  )}
                </div>
              ) : (
                <p className="text-slate-400">
                  No multi-point GPS history recorded yet for this vehicle. Click "Step Tick" or run `simulate_fleet` to build live history.
                </p>
              )}
            </div>
          )}

          {/* Selected Vehicle Telemetry Drawer */}
          {selectedVehicle && (
            <div className="p-3.5 rounded-xl bg-[#111827] border border-cyan-500/35 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <div className="flex items-center gap-2">
                  <Activity className="w-4 h-4 text-cyan-400" />
                  <span className="font-bold text-white text-sm">{selectedVehicle.vehicle_code}</span>
                  <span className="text-slate-400">({selectedVehicle.registration_number})</span>
                  <span className="px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 text-[10px] font-semibold">
                    {getTelemetryStatus(selectedVehicle)}
                  </span>
                </div>
                <p className="text-slate-400 mt-1">
                  Driver: <b className="text-slate-200">{selectedVehicle.driver_name || "Unassigned"}</b> · Coords:{" "}
                  {selectedVehicle.latitude?.toFixed(5)}, {selectedVehicle.longitude?.toFixed(5)} · Active Trip:{" "}
                  <b className="text-emerald-400">{selectedVehicle.active_trip_code || "None"}</b>
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-3 text-slate-200">
                <span>Speed: <b>{selectedVehicle.speed_kmh} km/h</b></span>
                <span>Heading: <b>{Math.round(selectedVehicle.heading || 0)}°</b></span>
                <span>Temp: <b>{selectedVehicle.engine_temp_c}°C</b></span>
                <span>Battery: <b>{selectedVehicle.battery_health_pct}%</b></span>
                <button
                  onClick={() => {
                    setReplayOpen(true);
                    loadHistoryReplay(selectedVehicle.id);
                  }}
                  className="px-2.5 py-1 rounded-lg bg-amber-500/20 text-amber-300 border border-amber-500/35 font-semibold hover:bg-amber-500/30"
                >
                  Replay History
                </button>
              </div>
            </div>
          )}
        </div>

        {/* 4. Right Panel: Live Alerts Feed + Geofences */}
        <div className="xl:col-span-3 bg-[#0B1120] border border-slate-800 rounded-2xl p-3 flex flex-col max-h-[640px]">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              Live Alerts ({alerts.length})
            </h3>
            <span className="text-[11px] text-slate-400">Auto-stream</span>
          </div>

          <div className="space-y-2.5 overflow-y-auto flex-1 pr-1">
            {alerts.length === 0 ? (
              <p className="text-xs text-slate-500 text-center py-10">No unresolved telematics alerts.</p>
            ) : (
              alerts.map((a) => (
                <div
                  key={a.id}
                  className={`p-3 rounded-xl border ${
                    a.severity === "CRITICAL"
                      ? "bg-rose-500/10 border-rose-500/35"
                      : "bg-amber-500/10 border-amber-500/30"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <span className="text-xs font-bold text-white">{a.vehicle_code}</span>
                      <span className="ml-1.5 text-[10px] text-slate-400">{a.registration_number}</span>
                    </div>
                    <span className="text-[10px] text-slate-400">
                      {a.created_at ? new Date(a.created_at).toLocaleTimeString() : ""}
                    </span>
                  </div>
                  <p className="text-[11px] font-semibold text-amber-300 mt-1">
                    {a.alert_type.replaceAll("_", " ")}
                  </p>
                  <p className="text-xs text-slate-300 mt-0.5">{a.message}</p>
                  <div className="mt-2.5 flex items-center justify-between gap-2">
                    <button
                      onClick={() => locateAlert(a)}
                      className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-lg bg-[#111827] text-cyan-300 border border-slate-700 hover:border-cyan-500/50"
                    >
                      <Crosshair className="w-3 h-3" /> Locate on Map
                    </button>
                    <button
                      onClick={() => resolveAlert(a.id)}
                      className="inline-flex items-center gap-1 text-[11px] px-2.5 py-1 rounded-lg bg-[#111827] text-emerald-300 border border-slate-700 hover:border-emerald-500/50"
                    >
                      <Check className="w-3 h-3" /> Resolve
                    </button>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="mt-3 pt-3 border-t border-slate-800">
            <p className="text-[11px] font-semibold text-slate-400 uppercase mb-1.5">Active Geofences</p>
            <div className="space-y-1">
              {geofences.map((gf) => (
                <div key={gf.id} className="flex items-center justify-between text-[11px] text-slate-300">
                  <span className="truncate">{gf.name}</span>
                  <span className="text-cyan-400 shrink-0">{gf.zone_type}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Manual GPS Telemetry Injection Modal */}
      {showInjectModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="w-full max-w-md bg-[#0B1120] border border-slate-700 rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Navigation className="w-4 h-4 text-cyan-400" />
                Ingest GPS Packet (`POST /api/tracking/update/`)
              </h3>
              <button onClick={() => setShowInjectModal(false)} className="text-slate-400 hover:text-white text-sm">
                ✕
              </button>
            </div>
            <form onSubmit={handleInjectGps} className="space-y-3 text-xs">
              <div>
                <label className="block text-slate-300 mb-1">Vehicle</label>
                <select
                  value={gpsForm.vehicle_id}
                  onChange={(e) => setGpsForm({ ...gpsForm, vehicle_id: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-white"
                >
                  {vehicles.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.vehicle_code} — {v.registration_number}
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 mb-1">Latitude</label>
                  <input
                    type="number"
                    step="0.000001"
                    value={gpsForm.lat}
                    onChange={(e) => setGpsForm({ ...gpsForm, lat: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Longitude</label>
                  <input
                    type="number"
                    step="0.000001"
                    value={gpsForm.lng}
                    onChange={(e) => setGpsForm({ ...gpsForm, lng: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-white"
                  />
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3">
                <div>
                  <label className="block text-slate-300 mb-1">Speed (km/h)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={gpsForm.speed}
                    onChange={(e) => setGpsForm({ ...gpsForm, speed: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Heading (0-360°)</label>
                  <input
                    type="number"
                    step="1"
                    value={gpsForm.heading}
                    onChange={(e) => setGpsForm({ ...gpsForm, heading: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-[#111827] border border-slate-700 text-white"
                  />
                </div>
                <div className="flex items-end pb-2">
                  <label className="inline-flex items-center gap-2 text-slate-200">
                    <input
                      type="checkbox"
                      checked={gpsForm.ignition}
                      onChange={(e) => setGpsForm({ ...gpsForm, ignition: e.target.checked })}
                    />
                    Ignition ON
                  </label>
                </div>
              </div>
              {injectStatus && <p className="text-emerald-400 font-medium">{injectStatus}</p>}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInjectModal(false)}
                  className="px-4 py-2 rounded-xl bg-[#111827] text-slate-300 border border-slate-700"
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-emerald-500 text-slate-950 font-semibold"
                >
                  Send GPS Packet
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
