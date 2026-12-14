import React, { useEffect, useState } from "react";
import { CheckCircle2, Plus, Route, Send, Trash2, Zap } from "lucide-react";
import LiveMap from "../components/LiveMap";
import api from "../services/api";

const INITIAL_STOPS = [
  { location_name: "Uppal Industrial Park", latitude: 17.4065, longitude: 78.5591, priority: 2, demand_kg: 1200 },
  { location_name: "Gachibowli Tech Hub", latitude: 17.4401, longitude: 78.3489, priority: 1, demand_kg: 1500 },
  { location_name: "Secunderabad Freight Yard", latitude: 17.4399, longitude: 78.4983, priority: 2, demand_kg: 900 },
  { location_name: "LB Nagar Distribution", latitude: 17.3457, longitude: 78.5522, priority: 3, demand_kg: 800 },
];

export default function RouteOptimizationPage() {
  const [vehicles, setVehicles] = useState([]);
  const [vehicleId, setVehicleId] = useState("");
  const [useOsrm, setUseOsrm] = useState(false);
  const [origin, setOrigin] = useState({
    location_name: "Shamshabad Cargo Hub",
    latitude: 17.2403,
    longitude: 78.4294,
  });
  const [destination, setDestination] = useState({
    location_name: "Medchal Logistics Terminal",
    latitude: 17.6295,
    longitude: 78.481,
  });
  const [stops, setStops] = useState(INITIAL_STOPS);
  const [result, setResult] = useState(null);
  const [selectedStrategy, setSelectedStrategy] = useState("SHORTEST_DISTANCE");
  const [loading, setLoading] = useState(false);
  const [dispatchMsg, setDispatchMsg] = useState("");

  useEffect(() => {
    api.get("/vehicles/").then((res) => {
      const list = res.data.results || res.data;
      setVehicles(list);
      if (list[0]) setVehicleId(String(list[0].id));
    });
  }, []);

  const handleOptimize = async () => {
    setLoading(true);
    setDispatchMsg("");
    try {
      const res = await api.post("/routes/optimize/", {
        name: `${origin.location_name} Multi-Stop Plan`,
        vehicle_id: vehicleId ? Number(vehicleId) : null,
        use_osrm: useOsrm,
        origin,
        destination,
        stops: stops.map((s) => ({
          ...s,
          latitude: Number(s.latitude),
          longitude: Number(s.longitude),
          priority: Number(s.priority),
          demand_kg: Number(s.demand_kg),
        })),
      });
      setResult(res.data);
      setSelectedStrategy("SHORTEST_DISTANCE");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    handleOptimize();
  }, []);

  const handleDispatchTrip = async () => {
    if (!result?.route_id) return;
    const res = await api.post("/routes/create-trip/", {
      route_id: result.route_id,
      vehicle_id: vehicleId ? Number(vehicleId) : null,
    });
    setDispatchMsg(`Dispatched Trip ${res.data.trip_code} on ${res.data.vehicle_code}!`);
  };

  const activeAlt =
    result?.alternatives?.find((a) => a.strategy === selectedStrategy) || result?.recommended || null;

  const mapPolylines = result
    ? (result.alternatives || []).map((alt) => ({
        coords: alt.polyline,
        color:
          alt.strategy === selectedStrategy
            ? "#10b981"
            : alt.strategy === "BASELINE"
            ? "#f43f5e"
            : "#38bdf8",
        weight: alt.strategy === selectedStrategy ? 5 : 2.5,
        opacity: alt.strategy === selectedStrategy ? 0.95 : 0.35,
        dashArray: alt.strategy === "BASELINE" ? "6 6" : null,
      }))
    : [];

  const mapStops = [
    { ...origin, kind: "origin" },
    ...(activeAlt?.ordered_stops || stops).map((s, idx) => ({ ...s, stop_order: s.stop_order || idx + 1 })),
    { ...destination, kind: "destination" },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Route className="w-6 h-6 text-cyan-400" /> Multi-Stop Route Optimization
          </h2>
          <p className="text-sm text-slate-400">
            2-Opt TSP & OSRM road routing comparing shortest distance, priority sequence, and fuel savings
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="inline-flex items-center gap-2 text-xs text-slate-300 bg-navy-900 border border-navy-700 px-3 py-2 rounded-xl">
            <input type="checkbox" checked={useOsrm} onChange={(e) => setUseOsrm(e.target.checked)} />
            Query OSRM Live Road API
          </label>
          <button
            onClick={handleOptimize}
            disabled={loading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-navy-950 font-semibold text-sm hover:opacity-95"
          >
            <Zap className="w-4 h-4" /> {loading ? "Optimizing..." : "Optimize Routes"}
          </button>
        </div>
      </div>

      {dispatchMsg && (
        <div className="p-3 rounded-xl bg-emerald-500/15 border border-emerald-500/35 text-xs text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" /> {dispatchMsg}
        </div>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Left: Stops Editor */}
        <div className="xl:col-span-4 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4 space-y-3">
          <div className="grid grid-cols-2 gap-2 text-xs">
            <div>
              <label className="text-slate-400">Assign Vehicle</label>
              <select
                value={vehicleId}
                onChange={(e) => setVehicleId(e.target.value)}
                className="w-full mt-1 px-2.5 py-2 rounded-xl bg-navy-800 border border-navy-700 text-white"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.vehicle_code} ({v.capacity_kg} kg)
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="text-slate-400">Origin Hub</label>
              <input
                value={origin.location_name}
                onChange={(e) => setOrigin({ ...origin, location_name: e.target.value })}
                className="w-full mt-1 px-2.5 py-2 rounded-xl bg-navy-800 border border-navy-700 text-white"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-1">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Delivery Stops ({stops.length})
            </h3>
            <button
              type="button"
              onClick={() =>
                setStops([
                  ...stops,
                  { location_name: `Stop ${stops.length + 1}`, latitude: 17.42, longitude: 78.47, priority: 2, demand_kg: 600 },
                ])
              }
              className="inline-flex items-center gap-1 text-xs text-cyan-400 hover:text-cyan-300"
            >
              <Plus className="w-3.5 h-3.5" /> Add Stop
            </button>
          </div>

          <div className="space-y-2 max-h-[340px] overflow-y-auto pr-1">
            {stops.map((s, idx) => (
              <div key={idx} className="p-2.5 rounded-xl bg-navy-800/80 border border-navy-700 text-xs space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <input
                    value={s.location_name}
                    onChange={(e) => {
                      const copy = [...stops];
                      copy[idx].location_name = e.target.value;
                      setStops(copy);
                    }}
                    className="flex-1 bg-transparent font-semibold text-white focus:outline-none"
                  />
                  <button
                    onClick={() => setStops(stops.filter((_, i) => i !== idx))}
                    className="text-rose-400 hover:text-rose-300"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
                <div className="grid grid-cols-4 gap-1.5">
                  <input
                    type="number"
                    step="0.001"
                    value={s.latitude}
                    onChange={(e) => {
                      const copy = [...stops];
                      copy[idx].latitude = e.target.value;
                      setStops(copy);
                    }}
                    className="px-2 py-1 rounded bg-navy-900 border border-navy-700 text-slate-200"
                    title="Latitude"
                  />
                  <input
                    type="number"
                    step="0.001"
                    value={s.longitude}
                    onChange={(e) => {
                      const copy = [...stops];
                      copy[idx].longitude = e.target.value;
                      setStops(copy);
                    }}
                    className="px-2 py-1 rounded bg-navy-900 border border-navy-700 text-slate-200"
                    title="Longitude"
                  />
                  <select
                    value={s.priority}
                    onChange={(e) => {
                      const copy = [...stops];
                      copy[idx].priority = Number(e.target.value);
                      setStops(copy);
                    }}
                    className="px-1.5 py-1 rounded bg-navy-900 border border-navy-700 text-slate-200"
                  >
                    <option value={1}>P1 High</option>
                    <option value={2}>P2 Med</option>
                    <option value={3}>P3 Low</option>
                  </select>
                  <input
                    type="number"
                    value={s.demand_kg}
                    onChange={(e) => {
                      const copy = [...stops];
                      copy[idx].demand_kg = e.target.value;
                      setStops(copy);
                    }}
                    className="px-2 py-1 rounded bg-navy-900 border border-navy-700 text-slate-200"
                    title="Demand (kg)"
                  />
                </div>
              </div>
            ))}
          </div>

          <div className="text-xs">
            <label className="text-slate-400">Destination Terminal</label>
            <input
              value={destination.location_name}
              onChange={(e) => setDestination({ ...destination, location_name: e.target.value })}
              className="w-full mt-1 px-2.5 py-2 rounded-xl bg-navy-800 border border-navy-700 text-white"
            />
          </div>
        </div>

        {/* Center: Map */}
        <div className="xl:col-span-5 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-3">
          <LiveMap routePolylines={mapPolylines} stops={mapStops} height="500px" />
        </div>

        {/* Right: Route Summary & Comparison */}
        <div className="xl:col-span-3 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4 flex flex-col justify-between gap-4">
          {activeAlt ? (
            <>
              <div className="space-y-3">
                <h3 className="text-sm font-bold text-white">Route Summary</h3>
                <div className="space-y-2 text-xs">
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Engine</span>
                    <span className="text-cyan-400 font-semibold">{activeAlt.engine}</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Total Stops</span>
                    <span className="text-white font-bold">{activeAlt.ordered_stops?.length}</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Total Distance</span>
                    <span className="text-white font-bold">{activeAlt.total_distance_km} km</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Est. Drive Time</span>
                    <span className="text-white font-bold">{activeAlt.estimated_duration_min} min</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Est. Fuel Cost</span>
                    <span className="text-amber-300 font-bold">₹{activeAlt.estimated_fuel_cost}</span>
                  </div>
                  <div className="flex justify-between py-1.5 border-b border-navy-800">
                    <span className="text-slate-400">Fuel Savings vs Unoptimized</span>
                    <span className="text-emerald-400 font-bold">-{activeAlt.fuel_savings_pct}%</span>
                  </div>
                </div>

                <div className="pt-2">
                  <p className="text-[11px] font-semibold text-slate-400 uppercase mb-2">Compare Routes</p>
                  <div className="space-y-1.5">
                    {(result?.alternatives || []).map((alt) => (
                      <button
                        key={alt.strategy}
                        onClick={() => setSelectedStrategy(alt.strategy)}
                        className={`w-full text-left p-2.5 rounded-xl border text-xs transition-colors ${
                          selectedStrategy === alt.strategy
                            ? "bg-emerald-500/15 border-emerald-500/40 text-white"
                            : "bg-navy-800/60 border-navy-700 text-slate-300 hover:border-navy-500"
                        }`}
                      >
                        <div className="font-semibold">{alt.label}</div>
                        <div className="text-[11px] text-slate-400 mt-0.5">
                          {alt.total_distance_km} km · {alt.estimated_duration_min} min · ₹{alt.estimated_fuel_cost}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              <button
                onClick={handleDispatchTrip}
                className="w-full py-2.5 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-xs flex items-center justify-center gap-1.5 hover:bg-emerald-400"
              >
                <Send className="w-3.5 h-3.5" /> Dispatch as Active Trip
              </button>
            </>
          ) : (
            <p className="text-xs text-slate-400">Click Optimize Routes to compute stop sequence.</p>
          )}
        </div>
      </div>
    </div>
  );
}
