import React, { useMemo, useState } from "react";
import {
  AlertTriangle,
  Check,
  Navigation,
  Play,
  Radio,
  RefreshCw,
  Search,
  Send,
  Square,
  StepForward,
  Thermometer,
} from "lucide-react";
import LiveMap from "../components/LiveMap";
import { useLiveTracking } from "../hooks/useLiveTracking";
import api from "../services/api";

export default function LiveTrackingPage() {
  const {
    vehicles,
    alerts,
    geofences,
    trails,
    simulator,
    wsConnected,
    refresh,
    startSimulator,
    stopSimulator,
    stepSimulator,
    resolveAlert,
  } = useLiveTracking();

  const [search, setSearch] = useState("");
  const [selectedId, setSelectedId] = useState(null);
  const [showInjectModal, setShowInjectModal] = useState(false);
  const [gpsForm, setGpsForm] = useState({
    vehicle_id: "",
    latitude: "17.4126",
    longitude: "78.4612",
    speed_kmh: "88",
    engine_temp_c: "94",
  });
  const [injectStatus, setInjectStatus] = useState("");

  const filteredVehicles = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return vehicles;
    return vehicles.filter(
      (v) =>
        v.vehicle_code.toLowerCase().includes(q) ||
        (v.registration_number || "").toLowerCase().includes(q) ||
        (v.driver_name || "").toLowerCase().includes(q)
    );
  }, [vehicles, search]);

  const activeRoutePolylines = useMemo(
    () =>
      vehicles
        .filter((v) => v.active_trip_route && v.active_trip_route.length >= 2)
        .map((v) => ({
          coords: v.active_trip_route,
          color: v.id === selectedId ? "#10b981" : "#38bdf8",
          weight: v.id === selectedId ? 4.5 : 2.5,
          opacity: v.id === selectedId ? 0.9 : 0.45,
        })),
    [vehicles, selectedId]
  );

  const selectedVehicle = vehicles.find((v) => v.id === selectedId) || null;

  const handleInjectGps = async (e) => {
    e.preventDefault();
    setInjectStatus("");
    try {
      const targetId = Number(gpsForm.vehicle_id || vehicles[0]?.id);
      const res = await api.post("/tracking/update/", {
        vehicle_id: targetId,
        latitude: Number(gpsForm.latitude),
        longitude: Number(gpsForm.longitude),
        speed_kmh: Number(gpsForm.speed_kmh),
        engine_temp_c: Number(gpsForm.engine_temp_c),
        is_simulated: false,
      });
      setInjectStatus(
        `GPS ingested! ${res.data.alerts_triggered?.length || 0} alert(s) triggered.`
      );
      refresh();
    } catch (err) {
      setInjectStatus(err.response?.data?.detail || "Failed to send telemetry.");
    }
  };

  return (
    <div className="space-y-4">
      {/* Command Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
        <div>
          <div className="flex items-center gap-2">
            <Radio className="w-5 h-5 text-emerald-400 animate-pulse" />
            <h2 className="text-xl font-bold text-white">Real-Time GPS Tracking Center</h2>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Django Channels WebSocket stream · Tick #{simulator.tick_count || 0} ·{" "}
            {wsConnected ? "Connected" : "Reconnecting"}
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
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-emerald-500 text-navy-950 hover:bg-emerald-400"
            >
              <Play className="w-3.5 h-3.5" /> Start Live Stream
            </button>
          )}
          <button
            onClick={stepSimulator}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-navy-800 text-cyan-300 border border-navy-600 hover:bg-navy-700"
          >
            <StepForward className="w-3.5 h-3.5" /> Step Tick
          </button>
          <button
            onClick={() => {
              setGpsForm((f) => ({ ...f, vehicle_id: String(selectedId || vehicles[0]?.id || "") }));
              setShowInjectModal(true);
            }}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 hover:bg-cyan-500/25"
          >
            <Send className="w-3.5 h-3.5" /> Send GPS Ping
          </button>
          <button
            onClick={refresh}
            className="p-2 rounded-xl bg-navy-800 text-slate-300 border border-navy-700 hover:text-white"
            title="Refresh snapshot"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>
      </div>

      {/* Main Grid: Vehicle List | Interactive Map | Live Alerts */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Vehicle Telemetry List */}
        <div className="xl:col-span-3 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-3 flex flex-col max-h-[600px]">
          <div className="relative mb-3">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search vehicle or driver..."
              className="w-full pl-9 pr-3 py-2 rounded-xl bg-navy-800 border border-navy-700 text-xs text-white focus:outline-none focus:border-cyan-400"
            />
          </div>
          <div className="space-y-2 overflow-y-auto flex-1 pr-1">
            {filteredVehicles.map((v) => {
              const isSelected = v.id === selectedId;
              return (
                <button
                  key={v.id}
                  onClick={() => setSelectedId(v.id)}
                  className={`w-full text-left p-3 rounded-xl border transition-all ${
                    isSelected
                      ? "bg-cyan-500/15 border-cyan-400/60"
                      : "bg-navy-800/70 border-navy-700/80 hover:border-navy-500"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-white">{v.vehicle_code}</span>
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
                        v.status === "ACTIVE"
                          ? "bg-emerald-500/20 text-emerald-300"
                          : v.status === "UNDER_MAINTENANCE"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-cyan-500/20 text-cyan-300"
                      }`}
                    >
                      {Math.round(v.speed_kmh || 0)} km/h
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-0.5 truncate">
                    {v.registration_number} · {v.driver_name || "Unassigned"}
                  </p>
                  <div className="mt-2 flex items-center justify-between text-[11px] text-slate-300">
                    <span className="flex items-center gap-1">
                      <Thermometer className="w-3 h-3 text-amber-400" />
                      {v.engine_temp_c}°C
                    </span>
                    <span>Fuel: {v.tank_level_pct}%</span>
                  </div>
                </button>
              );
            })}
          </div>
        </div>

        {/* Interactive Leaflet Map */}
        <div className="xl:col-span-6 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-3 flex flex-col">
          <LiveMap
            vehicles={vehicles}
            trails={trails}
            geofences={geofences}
            routePolylines={activeRoutePolylines}
            selectedVehicleId={selectedId}
            onSelectVehicle={(v) => setSelectedId(v.id)}
            height="540px"
          />
          {selectedVehicle && (
            <div className="mt-3 p-3 rounded-xl bg-navy-800/90 border border-navy-700 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div>
                <span className="font-bold text-cyan-400">{selectedVehicle.vehicle_code}</span>{" "}
                <span className="text-slate-300">({selectedVehicle.model_name})</span>
                <p className="text-slate-400">
                  Coords: {selectedVehicle.latitude?.toFixed(5)}, {selectedVehicle.longitude?.toFixed(5)} · Heading:{" "}
                  {selectedVehicle.heading}°
                </p>
              </div>
              <div className="flex items-center gap-4 text-slate-200">
                <span>Speed: <b>{selectedVehicle.speed_kmh} km/h</b></span>
                <span>Temp: <b>{selectedVehicle.engine_temp_c}°C</b></span>
                <span>Battery: <b>{selectedVehicle.battery_health_pct}%</b></span>
              </div>
            </div>
          )}
        </div>

        {/* Live Alerts & Geofences */}
        <div className="xl:col-span-3 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-3 flex flex-col max-h-[600px]">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-white flex items-center gap-1.5">
              <AlertTriangle className="w-4 h-4 text-amber-400" />
              Live Alerts ({alerts.length})
            </h3>
          </div>
          <div className="space-y-2.5 overflow-y-auto flex-1 pr-1">
            {alerts.length === 0 ? (
              <p className="text-xs text-slate-400 text-center py-8">No unresolved alerts.</p>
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
                    <span className="text-[11px] font-bold text-white">{a.vehicle_code}</span>
                    <button
                      onClick={() => resolveAlert(a.id)}
                      className="inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded-md bg-navy-800 text-emerald-300 hover:bg-navy-700"
                    >
                      <Check className="w-3 h-3" /> Resolve
                    </button>
                  </div>
                  <p className="text-[11px] font-semibold text-amber-300 mt-1">
                    {a.alert_type.replaceAll("_", " ")}
                  </p>
                  <p className="text-xs text-slate-300 mt-0.5">{a.message}</p>
                </div>
              ))
            )}
          </div>
          <div className="mt-3 pt-3 border-t border-navy-800">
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
          <div className="w-full max-w-md bg-navy-900 border border-navy-700 rounded-2xl p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-bold text-white flex items-center gap-2">
                <Navigation className="w-4 h-4 text-cyan-400" />
                Ingest GPS Device Payload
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
                  className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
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
                    value={gpsForm.latitude}
                    onChange={(e) => setGpsForm({ ...gpsForm, latitude: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Longitude</label>
                  <input
                    type="number"
                    step="0.000001"
                    value={gpsForm.longitude}
                    onChange={(e) => setGpsForm({ ...gpsForm, longitude: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                  />
                </div>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-slate-300 mb-1">Speed (km/h)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={gpsForm.speed_kmh}
                    onChange={(e) => setGpsForm({ ...gpsForm, speed_kmh: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 mb-1">Engine Temp (°C)</label>
                  <input
                    type="number"
                    step="0.1"
                    value={gpsForm.engine_temp_c}
                    onChange={(e) => setGpsForm({ ...gpsForm, engine_temp_c: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                  />
                </div>
              </div>
              {injectStatus && <p className="text-emerald-400 font-medium">{injectStatus}</p>}
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowInjectModal(false)}
                  className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300"
                >
                  Close
                </button>
                <button
                  type="submit"
                  className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold"
                >
                  Send Telemetry
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
