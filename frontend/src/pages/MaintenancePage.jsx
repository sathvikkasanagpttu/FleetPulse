import React, { useEffect, useState } from "react";
import { Brain, Cpu, Plus, RefreshCw, Wrench } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../services/api";

export default function MaintenancePage() {
  const [predictions, setPredictions] = useState([]);
  const [records, setRecords] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [metrics, setMetrics] = useState(null);
  const [showLogModal, setShowLogModal] = useState(false);
  const [simFeatures, setSimFeatures] = useState({
    vehicle_age_years: 4,
    total_distance_km: 78000,
    km_since_last_service: 19000,
    days_since_last_service: 210,
    historical_breakdowns: 3,
    engine_temp_c: 105,
    battery_health_pct: 52,
    previous_maintenance_cost: 24800,
  });
  const [simResult, setSimResult] = useState(null);
  const [serviceForm, setServiceForm] = useState({
    vehicle: "",
    service_type: "ROUTINE",
    description: "Scheduled preventive maintenance & oil change",
    cost: 12000,
    components_replaced: "Engine oil, filters",
    status: "COMPLETED",
  });

  const loadAll = async () => {
    const [pRes, rRes, vRes, mRes] = await Promise.all([
      api.get("/maintenance/predictions/"),
      api.get("/maintenance/records/"),
      api.get("/vehicles/"),
      api.get("/maintenance/model-metrics/"),
    ]);
    setPredictions(pRes.data.results || pRes.data);
    setRecords(rRes.data.results || rRes.data);
    const vList = vRes.data.results || vRes.data;
    setVehicles(vList);
    setMetrics(mRes.data);
    if (!serviceForm.vehicle && vList[0]) {
      setServiceForm((f) => ({ ...f, vehicle: vList[0].id }));
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handlePredictAll = async () => {
    await api.post("/maintenance/predict-all/");
    loadAll();
  };

  const handleSimulate = async () => {
    const res = await api.post("/maintenance/predict/", { features: simFeatures });
    setSimResult(res.data);
  };

  const handleLogService = async (e) => {
    e.preventDefault();
    await api.post("/maintenance/records/", {
      ...serviceForm,
      vehicle: Number(serviceForm.vehicle),
      cost: Number(serviceForm.cost),
    });
    setShowLogModal(false);
    loadAll();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Cpu className="w-6 h-6 text-emerald-400" /> AI Predictive Maintenance & Service Logs
          </h2>
          <p className="text-sm text-slate-400">
            Random Forest Classifier predicting failure risk from odometer, service history, engine temp & battery health
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handlePredictAll}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-navy-800 border border-navy-600 text-cyan-300 text-xs font-semibold hover:bg-navy-700"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Re-score All Fleet
          </button>
          <button
            onClick={() => setShowLogModal(true)}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 text-xs font-semibold hover:bg-emerald-400"
          >
            <Plus className="w-4 h-4" /> Log Maintenance
          </button>
        </div>
      </div>

      {/* ML Model Performance & Feature Importance + What-If Simulator */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-6 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <Brain className="w-4 h-4 text-cyan-400" /> ML Model Telemetry ({metrics?.model_name || "RandomForest"})
            </h3>
            {metrics && (
              <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/15 text-emerald-300 font-semibold">
                Accuracy: {(metrics.accuracy * 100).toFixed(1)}% · CV: {(metrics.cv_5fold_accuracy * 100).toFixed(1)}%
              </span>
            )}
          </div>
          <p className="text-xs text-slate-400 mb-3">
            Trained on {metrics?.dataset_rows || 1500} historical maintenance records · Top predictive features:
          </p>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={(metrics?.feature_importances || []).slice(0, 6)} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                <YAxis type="category" dataKey="feature" stroke="#cbd5e1" fontSize={11} width={155} />
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
                <Bar dataKey="importance" fill="#06b6d4" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Interactive What-If Risk Predictor */}
        <div className="lg:col-span-6 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-white">Interactive Maintenance Risk Simulator</h3>
            <button
              onClick={handleSimulate}
              className="px-3 py-1.5 rounded-xl bg-cyan-500 text-navy-950 font-semibold text-xs hover:bg-cyan-400"
            >
              Run ML Prediction
            </button>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 text-xs">
            {[
              ["Engine Temp (°C)", "engine_temp_c"],
              ["KM Since Service", "km_since_last_service"],
              ["Battery Health (%)", "battery_health_pct"],
              ["Breakdowns", "historical_breakdowns"],
            ].map(([lbl, key]) => (
              <div key={key}>
                <label className="text-slate-400 text-[11px]">{lbl}</label>
                <input
                  type="number"
                  value={simFeatures[key]}
                  onChange={(e) => setSimFeatures({ ...simFeatures, [key]: Number(e.target.value) })}
                  className="w-full mt-1 px-2.5 py-1.5 rounded-lg bg-navy-800 border border-navy-600 text-white"
                />
              </div>
            ))}
          </div>
          {simResult && (
            <div className="p-3.5 rounded-xl bg-navy-800/90 border border-navy-700 text-xs space-y-1.5">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">Predicted Risk:</span>
                <span
                  className={`px-2.5 py-0.5 rounded-full font-bold ${
                    simResult.maintenance_risk === "HIGH"
                      ? "bg-rose-500/20 text-rose-300"
                      : simResult.maintenance_risk === "MEDIUM"
                      ? "bg-amber-500/20 text-amber-300"
                      : "bg-emerald-500/20 text-emerald-300"
                  }`}
                >
                  {simResult.maintenance_risk} (Score: {simResult.risk_score}/100)
                </span>
              </div>
              <p className="text-slate-300">{simResult.recommendation}</p>
              <p className="text-[11px] text-slate-400">
                Factors: {(simResult.top_factors || []).join(" · ")}
              </p>
            </div>
          )}
        </div>
      </div>

      {/* Fleet Risk Matrix */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        {predictions.map((p) => (
          <div
            key={p.id}
            className={`p-4 rounded-2xl border bg-navy-900/90 ${
              p.risk_level === "HIGH"
                ? "border-rose-500/45"
                : p.risk_level === "MEDIUM"
                ? "border-amber-500/40"
                : "border-navy-700/80"
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-sm font-bold text-cyan-400">{p.vehicle_code}</span>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[11px] font-bold ${
                  p.risk_level === "HIGH"
                    ? "bg-rose-500/20 text-rose-300"
                    : p.risk_level === "MEDIUM"
                    ? "bg-amber-500/20 text-amber-300"
                    : "bg-emerald-500/20 text-emerald-300"
                }`}
              >
                {p.risk_level} · {p.risk_score}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">{p.model_name}</p>
            <div className="w-full h-2 rounded-full bg-navy-800 mt-3 overflow-hidden">
              <div
                className={`h-full ${
                  p.risk_level === "HIGH"
                    ? "bg-rose-500"
                    : p.risk_level === "MEDIUM"
                    ? "bg-amber-500"
                    : "bg-emerald-500"
                }`}
                style={{ width: `${Math.min(100, p.risk_score)}%` }}
              />
            </div>
            <p className="mt-2.5 text-xs text-slate-300">{p.recommendation}</p>
            <ul className="mt-2 space-y-0.5 text-[11px] text-slate-400">
              {(p.top_factors || []).slice(0, 2).map((f, idx) => (
                <li key={idx}>• {f}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {/* Maintenance Service History */}
      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <div className="px-4 py-3 border-b border-navy-800 flex items-center gap-2">
          <Wrench className="w-4 h-4 text-amber-400" />
          <h3 className="text-sm font-semibold text-white">Service & Component Replacement History</h3>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="bg-navy-800/80 text-xs uppercase text-slate-400 border-b border-navy-700">
            <tr>
              <th className="px-4 py-3">Date</th>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Service Type</th>
              <th className="px-4 py-3">Components</th>
              <th className="px-4 py-3">Odometer</th>
              <th className="px-4 py-3">Cost</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {records.map((r) => (
              <tr key={r.id} className="hover:bg-navy-800/40">
                <td className="px-4 py-3 text-xs text-slate-300">{r.service_date}</td>
                <td className="px-4 py-3 font-bold text-cyan-400">{r.vehicle_code}</td>
                <td className="px-4 py-3 text-slate-200">{r.service_type.replace("_", " ")}</td>
                <td className="px-4 py-3 text-xs text-slate-400">{r.components_replaced || r.description}</td>
                <td className="px-4 py-3 text-slate-300">{Number(r.odometer_at_service_km).toLocaleString()} km</td>
                <td className="px-4 py-3 font-semibold text-white">₹{Number(r.cost).toLocaleString()}</td>
                <td className="px-4 py-3">
                  <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-500/15 text-emerald-300">{r.status}</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showLogModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleLogService} className="w-full max-w-md bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">Log Maintenance Service</h3>
            <select
              value={serviceForm.vehicle}
              onChange={(e) => setServiceForm({ ...serviceForm, vehicle: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            >
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.vehicle_code} — {v.model_name}
                </option>
              ))}
            </select>
            <select
              value={serviceForm.service_type}
              onChange={(e) => setServiceForm({ ...serviceForm, service_type: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            >
              <option value="ROUTINE">Routine Service</option>
              <option value="OIL_CHANGE">Oil & Filter Change</option>
              <option value="BRAKE">Brake Inspection & Repair</option>
              <option value="ENGINE">Engine Overhaul</option>
              <option value="BATTERY">Battery Replacement</option>
              <option value="TIRE">Tire Rotation / Replacement</option>
            </select>
            <input
              type="number"
              placeholder="Cost (₹)"
              value={serviceForm.cost}
              onChange={(e) => setServiceForm({ ...serviceForm, cost: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <input
              placeholder="Components Replaced"
              value={serviceForm.components_replaced}
              onChange={(e) => setServiceForm({ ...serviceForm, components_replaced: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <textarea
              placeholder="Notes"
              value={serviceForm.description}
              onChange={(e) => setServiceForm({ ...serviceForm, description: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowLogModal(false)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Save & Re-score Risk
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
