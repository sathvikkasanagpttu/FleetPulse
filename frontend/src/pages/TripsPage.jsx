import React, { useEffect, useState } from "react";
import { CheckCircle2, Navigation, Play, Plus } from "lucide-react";
import api from "../services/api";

export default function TripsPage() {
  const [trips, setTrips] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [showCreate, setShowCreate] = useState(false);
  const [completeModal, setCompleteModal] = useState(null);
  const [completeResult, setCompleteResult] = useState(null);
  const [completeForm, setCompleteForm] = useState({ actual_distance_km: "", actual_fuel_liters: "" });
  const [form, setForm] = useState({
    trip_code: `TRP-${Math.floor(1000 + Math.random() * 9000)}`,
    vehicle: "",
    driver: "",
    source_name: "Shamshabad Cargo Hub",
    source_lat: 17.2403,
    source_lng: 78.4294,
    destination_name: "Uppal Industrial Park",
    destination_lat: 17.4065,
    destination_lng: 78.5591,
    planned_distance_km: 42,
    estimated_duration_min: 70,
    scheduled_start: new Date().toISOString().slice(0, 16),
  });

  const loadData = async () => {
    const [tRes, vRes, dRes] = await Promise.all([
      api.get("/trips/"),
      api.get("/vehicles/"),
      api.get("/drivers/"),
    ]);
    setTrips(tRes.data.results || tRes.data);
    const vList = vRes.data.results || vRes.data;
    const dList = dRes.data.results || dRes.data;
    setVehicles(vList);
    setDrivers(dList);
    if (!form.vehicle && vList[0]) {
      setForm((f) => ({ ...f, vehicle: vList[0].id, driver: dList[0]?.id || "" }));
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    await api.post("/trips/", {
      ...form,
      vehicle: Number(form.vehicle),
      driver: Number(form.driver),
      planned_distance_km: Number(form.planned_distance_km),
      estimated_duration_min: Number(form.estimated_duration_min),
      planned_fuel_liters: Number((Number(form.planned_distance_km) / 5.2).toFixed(1)),
    });
    setShowCreate(false);
    loadData();
  };

  const handleStart = async (tripId) => {
    await api.post(`/trips/${tripId}/start/`);
    loadData();
  };

  const handleCompleteSubmit = async (e) => {
    e.preventDefault();
    const res = await api.post(`/trips/${completeModal.id}/complete/`, {
      actual_distance_km: Number(completeForm.actual_distance_km),
      actual_fuel_liters: Number(completeForm.actual_fuel_liters),
    });
    setCompleteModal(null);
    setCompleteResult(res.data);
    loadData();
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Navigation className="w-6 h-6 text-emerald-400" /> Trip Management & Dispatch
          </h2>
          <p className="text-sm text-slate-400">
            Completing a trip automatically updates vehicle distance, driver performance, and ML maintenance risk
          </p>
        </div>
        <button
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-sm hover:bg-emerald-400"
        >
          <Plus className="w-4 h-4" /> Create Trip
        </button>
      </div>

      {completeResult && (
        <div className="p-4 rounded-2xl bg-emerald-500/10 border border-emerald-500/35 text-xs text-emerald-200 flex flex-wrap items-center justify-between gap-3">
          <div>
            <b>Trip {completeResult.trip?.trip_code} Completed!</b> Connected updates applied: Vehicle Odometer ={" "}
            <b>{completeResult.vehicle_total_distance_km} km</b> · Driver Score ={" "}
            <b>{completeResult.driver_performance_score}%</b> · Re-evaluated AI Maintenance Risk ={" "}
            <b>{completeResult.maintenance_risk} ({completeResult.maintenance_risk_score})</b>
          </div>
          <button onClick={() => setCompleteResult(null)} className="text-slate-300 hover:text-white">
            Dismiss
          </button>
        </div>
      )}

      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-navy-800/80 text-xs uppercase text-slate-400 border-b border-navy-700">
            <tr>
              <th className="px-4 py-3">Trip Code</th>
              <th className="px-4 py-3">Route</th>
              <th className="px-4 py-3">Vehicle & Driver</th>
              <th className="px-4 py-3">Distance</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {trips.map((t) => (
              <tr key={t.id} className="hover:bg-navy-800/40">
                <td className="px-4 py-3 font-bold text-cyan-400">{t.trip_code}</td>
                <td className="px-4 py-3">
                  <div className="text-white font-medium">
                    {t.source_name} → {t.destination_name}
                  </div>
                  <div className="text-xs text-slate-400">{t.stops?.length || 0} intermediate stops</div>
                </td>
                <td className="px-4 py-3 text-xs">
                  <div className="text-slate-200 font-semibold">{t.vehicle_code}</div>
                  <div className="text-slate-400">{t.driver_name}</div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-200">
                  {t.status === "COMPLETED" ? `${t.actual_distance_km} km` : `${t.planned_distance_km} km (est.)`}
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                      t.status === "COMPLETED"
                        ? "bg-emerald-500/15 text-emerald-300"
                        : t.status === "IN_PROGRESS"
                        ? "bg-cyan-500/15 text-cyan-300"
                        : "bg-slate-600/30 text-slate-300"
                    }`}
                  >
                    {t.status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-3 text-right space-x-2">
                  {t.status === "PLANNED" && (
                    <button
                      onClick={() => handleStart(t.id)}
                      className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-cyan-500/20 text-cyan-300 text-xs font-semibold hover:bg-cyan-500/30"
                    >
                      <Play className="w-3 h-3" /> Start
                    </button>
                  )}
                  {(t.status === "IN_PROGRESS" || t.status === "PLANNED") && (
                    <button
                      onClick={() => {
                        setCompleteModal(t);
                        setCompleteForm({
                          actual_distance_km: String(t.planned_distance_km || 40),
                          actual_fuel_liters: String(t.planned_fuel_liters || 8),
                        });
                      }}
                      className="inline-flex items-center gap-1 px-3 py-1 rounded-lg bg-emerald-500/20 text-emerald-300 text-xs font-semibold hover:bg-emerald-500/30"
                    >
                      <CheckCircle2 className="w-3 h-3" /> Complete
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Create Trip Modal */}
      {showCreate && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="w-full max-w-lg bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">Dispatch New Trip</h3>
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Trip Code"
                value={form.trip_code}
                onChange={(e) => setForm({ ...form, trip_code: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                type="datetime-local"
                value={form.scheduled_start}
                onChange={(e) => setForm({ ...form, scheduled_start: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <select
                value={form.vehicle}
                onChange={(e) => setForm({ ...form, vehicle: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.vehicle_code} ({v.model_name})
                  </option>
                ))}
              </select>
              <select
                value={form.driver}
                onChange={(e) => setForm({ ...form, driver: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              >
                {drivers.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.driver_code} - {d.full_name}
                  </option>
                ))}
              </select>
              <input
                required
                placeholder="Origin Name"
                value={form.source_name}
                onChange={(e) => setForm({ ...form, source_name: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                required
                placeholder="Destination Name"
                value={form.destination_name}
                onChange={(e) => setForm({ ...form, destination_name: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                type="number"
                placeholder="Planned Distance (km)"
                value={form.planned_distance_km}
                onChange={(e) => setForm({ ...form, planned_distance_km: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                type="number"
                placeholder="Est. Duration (min)"
                value={form.estimated_duration_min}
                onChange={(e) => setForm({ ...form, estimated_duration_min: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowCreate(false)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Create Trip
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Complete Trip Modal */}
      {completeModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleCompleteSubmit} className="w-full max-w-sm bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">Complete {completeModal.trip_code}</h3>
            <div>
              <label className="text-slate-400">Actual Distance (km)</label>
              <input
                type="number"
                step="0.1"
                required
                value={completeForm.actual_distance_km}
                onChange={(e) => setCompleteForm({ ...completeForm, actual_distance_km: e.target.value })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Actual Fuel Consumed (L)</label>
              <input
                type="number"
                step="0.1"
                required
                value={completeForm.actual_fuel_liters}
                onChange={(e) => setCompleteForm({ ...completeForm, actual_fuel_liters: e.target.value })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setCompleteModal(null)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Confirm Completion
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
