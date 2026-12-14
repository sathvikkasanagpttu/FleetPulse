import React, { useEffect, useState } from "react";
import { AlertTriangle, Fuel, Plus, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import KPICard from "../components/KPICard";
import api from "../services/api";

export default function FuelAnalyticsPage() {
  const [analytics, setAnalytics] = useState(null);
  const [records, setRecords] = useState([]);
  const [vehicles, setVehicles] = useState([]);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    vehicle: "",
    litres: "100",
    price_per_litre: "95",
    odometer_km: "45500",
    distance_since_last_km: "500",
    station_name: "IOCL Highway Hub",
  });

  const loadAll = async () => {
    const [aRes, rRes, vRes] = await Promise.all([
      api.get("/fuel/analytics/"),
      api.get("/fuel/"),
      api.get("/vehicles/"),
    ]);
    setAnalytics(aRes.data);
    setRecords(rRes.data.results || rRes.data);
    const vList = vRes.data.results || vRes.data;
    setVehicles(vList);
    if (!form.vehicle && vList[0]) {
      setForm((f) => ({ ...f, vehicle: vList[0].id, odometer_km: String(vList[0].total_distance_km + 500) }));
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    await api.post("/fuel/", {
      vehicle: Number(form.vehicle),
      litres: Number(form.litres),
      price_per_litre: Number(form.price_per_litre),
      odometer_km: Number(form.odometer_km),
      distance_since_last_km: Number(form.distance_since_last_km),
      station_name: form.station_name,
    });
    setShowModal(false);
    loadAll();
  };

  const summary = analytics?.summary || {};
  const previewCost = (Number(form.litres) || 0) * (Number(form.price_per_litre) || 0);
  const previewMileage = Number(form.litres) > 0 ? (Number(form.distance_since_last_km) || 0) / Number(form.litres) : 0;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Fuel className="w-6 h-6 text-amber-400" /> Fuel Consumption & Anomaly Analytics
          </h2>
          <p className="text-sm text-slate-400">
            Track fuel purchases, mileage (km/l), cost per kilometre, and abnormal consumption alerts
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-sm hover:bg-emerald-400"
        >
          <Plus className="w-4 h-4" /> Log Fuel Purchase
        </button>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Total Fuel Expense"
          value={`₹${Number(summary.total_cost || 0).toLocaleString()}`}
          subtitle={`${Number(summary.total_litres || 0).toLocaleString()} Litres total`}
          icon={Fuel}
        />
        <KPICard
          title="Fleet Avg Mileage"
          value={`${summary.average_mileage_kmpl ?? 0} km/l`}
          subtitle={`${Number(summary.total_distance_km || 0).toLocaleString()} km tracked`}
          badge="Target ≥ 5.0 km/l"
          badgeTone="emerald"
          icon={TrendingUp}
        />
        <KPICard
          title="Avg Cost per KM"
          value={`₹${summary.cost_per_km ?? 0}/km`}
          subtitle="Across all diesel/CNG units"
          icon={Fuel}
        />
        <KPICard
          title="Fuel Anomalies"
          value={summary.anomaly_count ?? 0}
          subtitle="Drops >25% below baseline"
          badge={(summary.anomaly_count ?? 0) > 0 ? "Investigate" : "Clean"}
          badgeTone={(summary.anomaly_count ?? 0) > 0 ? "rose" : "emerald"}
          icon={AlertTriangle}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-4">Vehicle-Wise Fuel Cost (₹)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics?.by_vehicle || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis dataKey="vehicle__vehicle_code" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
                <Bar dataKey="total_cost" name="Total Cost (₹)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-4">Monthly Fuel Cost Trends (₹)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={analytics?.monthly_trends || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis dataKey="month" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
                <Bar dataKey="cost" name="Monthly Spend (₹)" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Fuel Records Table */}
      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-navy-800/80 text-xs uppercase text-slate-400 border-b border-navy-700">
            <tr>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Station</th>
              <th className="px-4 py-3">Quantity</th>
              <th className="px-4 py-3">Total Cost</th>
              <th className="px-4 py-3">Distance</th>
              <th className="px-4 py-3">Mileage</th>
              <th className="px-4 py-3">Cost/KM</th>
              <th className="px-4 py-3">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {records.slice(0, 20).map((r) => (
              <tr key={r.id} className="hover:bg-navy-800/40">
                <td className="px-4 py-3 font-bold text-cyan-400">{r.vehicle_code}</td>
                <td className="px-4 py-3 text-xs text-slate-300">{r.station_name}</td>
                <td className="px-4 py-3 text-slate-200">{r.litres} L @ ₹{r.price_per_litre}</td>
                <td className="px-4 py-3 font-semibold text-white">₹{Number(r.total_cost).toLocaleString()}</td>
                <td className="px-4 py-3 text-slate-300">{r.distance_since_last_km} km</td>
                <td className="px-4 py-3 font-semibold text-emerald-400">{r.calculated_mileage_kmpl} km/l</td>
                <td className="px-4 py-3 text-slate-200">₹{r.cost_per_km}</td>
                <td className="px-4 py-3">
                  {r.is_anomaly ? (
                    <span title={r.anomaly_reason} className="px-2 py-0.5 rounded-full text-xs font-bold bg-rose-500/20 text-rose-300">
                      Anomaly
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded-full text-xs bg-emerald-500/15 text-emerald-300">Normal</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {showModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleSubmit} className="w-full max-w-md bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">Record Fuel Purchase</h3>
            <div>
              <label className="text-slate-400">Vehicle</label>
              <select
                value={form.vehicle}
                onChange={(e) => setForm({ ...form, vehicle: e.target.value })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              >
                {vehicles.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.vehicle_code} — {v.model_name}
                  </option>
                ))}
              </select>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="text-slate-400">Litres</label>
                <input
                  type="number"
                  step="0.1"
                  required
                  value={form.litres}
                  onChange={(e) => setForm({ ...form, litres: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
              <div>
                <label className="text-slate-400">Price / Litre (₹)</label>
                <input
                  type="number"
                  step="0.1"
                  required
                  value={form.price_per_litre}
                  onChange={(e) => setForm({ ...form, price_per_litre: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
              <div>
                <label className="text-slate-400">Distance Since Last Fill (km)</label>
                <input
                  type="number"
                  step="0.1"
                  required
                  value={form.distance_since_last_km}
                  onChange={(e) => setForm({ ...form, distance_since_last_km: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
              <div>
                <label className="text-slate-400">Odometer (km)</label>
                <input
                  type="number"
                  step="0.1"
                  required
                  value={form.odometer_km}
                  onChange={(e) => setForm({ ...form, odometer_km: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
            </div>
            <input
              placeholder="Fuel Station"
              value={form.station_name}
              onChange={(e) => setForm({ ...form, station_name: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <div className="p-3 rounded-xl bg-navy-800/80 border border-navy-700 flex justify-between text-slate-200">
              <span>Est. Cost: <b>₹{previewCost.toLocaleString()}</b></span>
              <span>Mileage: <b className="text-emerald-400">{previewMileage.toFixed(2)} km/l</b></span>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Save Record
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
