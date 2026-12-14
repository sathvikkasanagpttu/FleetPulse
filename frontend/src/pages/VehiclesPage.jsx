import React, { useEffect, useState } from "react";
import { Plus, Search, Trash2, Truck, UserCheck, Eye } from "lucide-react";
import api from "../services/api";

const EMPTY_FORM = {
  vehicle_code: "",
  registration_number: "",
  vehicle_type: "HEAVY_TRUCK",
  manufacturer: "",
  model_name: "",
  year: 2024,
  fuel_type: "DIESEL",
  fuel_capacity_liters: 300,
  capacity_kg: 18000,
  status: "ACTIVE",
  total_distance_km: 0,
  insurance_expiry: "2027-06-30",
  registration_expiry: "2028-06-30",
};

export default function VehiclesPage() {
  const [vehicles, setVehicles] = useState([]);
  const [drivers, setDrivers] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const [editingId, setEditingId] = useState(null);
  const [historyData, setHistoryData] = useState(null);

  const loadData = async () => {
    const [vRes, dRes] = await Promise.all([api.get("/vehicles/"), api.get("/drivers/")]);
    setVehicles(vRes.data.results || vRes.data);
    setDrivers(dRes.data.results || dRes.data);
  };

  useEffect(() => {
    loadData();
  }, []);

  const filtered = vehicles.filter((v) => {
    const q = search.toLowerCase();
    const matchesQ =
      !q ||
      v.vehicle_code.toLowerCase().includes(q) ||
      v.registration_number.toLowerCase().includes(q) ||
      v.model_name.toLowerCase().includes(q);
    const matchesSt = !statusFilter || v.status === statusFilter;
    return matchesQ && matchesSt;
  });

  const handleSave = async (e) => {
    e.preventDefault();
    if (editingId) {
      await api.patch(`/vehicles/${editingId}/`, form);
    } else {
      await api.post("/vehicles/", form);
    }
    setShowModal(false);
    setEditingId(null);
    setForm(EMPTY_FORM);
    loadData();
  };

  const handleDelete = async (id) => {
    if (!window.confirm("Delete this vehicle?")) return;
    await api.delete(`/vehicles/${id}/`);
    loadData();
  };

  const handleAssignDriver = async (vehicleId, driverId) => {
    await api.post(`/vehicles/${vehicleId}/assign-driver/`, {
      driver_id: driverId ? Number(driverId) : null,
    });
    loadData();
  };

  const openHistory = async (id) => {
    const res = await api.get(`/vehicles/${id}/history/`);
    setHistoryData(res.data);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Truck className="w-6 h-6 text-emerald-400" /> Vehicle Management
          </h2>
          <p className="text-sm text-slate-400">Register fleet assets, monitor compliance, and assign drivers</p>
        </div>
        <button
          onClick={() => {
            setEditingId(null);
            setForm(EMPTY_FORM);
            setShowModal(true);
          }}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-sm hover:bg-emerald-400"
        >
          <Plus className="w-4 h-4" /> Add Vehicle
        </button>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search ID, registration, or model..."
            className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-navy-900 border border-navy-700 text-sm text-white focus:outline-none focus:border-cyan-400"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3.5 py-2.5 rounded-xl bg-navy-900 border border-navy-700 text-sm text-white"
        >
          <option value="">All Statuses</option>
          <option value="ACTIVE">Active</option>
          <option value="IDLE">Idle</option>
          <option value="UNDER_MAINTENANCE">Under Maintenance</option>
          <option value="INACTIVE">Inactive</option>
        </select>
      </div>

      {/* Table */}
      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-navy-800/80 text-xs uppercase text-slate-400 border-b border-navy-700">
            <tr>
              <th className="px-4 py-3">Vehicle ID</th>
              <th className="px-4 py-3">Registration</th>
              <th className="px-4 py-3">Model & Fuel</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Assigned Driver</th>
              <th className="px-4 py-3">Odometer</th>
              <th className="px-4 py-3">AI Risk</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {filtered.map((v) => (
              <tr key={v.id} className="hover:bg-navy-800/40 transition-colors">
                <td className="px-4 py-3 font-bold text-cyan-400">
                  {v.vehicle_code}
                  {v.compliance_warning && (
                    <span className="ml-2 text-[10px] px-1.5 py-0.5 rounded bg-rose-500/20 text-rose-300">
                      Expiry Soon
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-slate-200">{v.registration_number}</td>
                <td className="px-4 py-3">
                  <div className="text-white font-medium">{v.manufacturer} {v.model_name}</div>
                  <div className="text-xs text-slate-400">{v.vehicle_type.replace("_", " ")} · {v.fuel_type}</div>
                </td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                      v.status === "ACTIVE"
                        ? "bg-emerald-500/15 text-emerald-300"
                        : v.status === "UNDER_MAINTENANCE"
                        ? "bg-amber-500/15 text-amber-300"
                        : "bg-cyan-500/15 text-cyan-300"
                    }`}
                  >
                    {v.status.replace("_", " ")}
                  </span>
                </td>
                <td className="px-4 py-3">
                  <div className="flex items-center gap-1.5">
                    <UserCheck className="w-3.5 h-3.5 text-slate-400" />
                    <select
                      value={v.current_driver || ""}
                      onChange={(e) => handleAssignDriver(v.id, e.target.value)}
                      className="bg-navy-800 border border-navy-700 rounded-lg px-2 py-1 text-xs text-slate-200"
                    >
                      <option value="">Unassigned</option>
                      {drivers.map((d) => (
                        <option key={d.id} value={d.id}>
                          {d.driver_code} - {d.full_name}
                        </option>
                      ))}
                    </select>
                  </div>
                </td>
                <td className="px-4 py-3 text-slate-200">{Number(v.total_distance_km).toLocaleString()} km</td>
                <td className="px-4 py-3">
                  {v.latest_risk ? (
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-bold ${
                        v.latest_risk.risk_level === "HIGH"
                          ? "bg-rose-500/20 text-rose-300"
                          : v.latest_risk.risk_level === "MEDIUM"
                          ? "bg-amber-500/20 text-amber-300"
                          : "bg-emerald-500/20 text-emerald-300"
                      }`}
                    >
                      {v.latest_risk.risk_level} ({v.latest_risk.risk_score})
                    </span>
                  ) : (
                    "-"
                  )}
                </td>
                <td className="px-4 py-3 text-right space-x-2">
                  <button
                    onClick={() => openHistory(v.id)}
                    className="p-1.5 rounded-lg bg-navy-800 text-cyan-300 hover:bg-navy-700"
                    title="View History"
                  >
                    <Eye className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => {
                      setEditingId(v.id);
                      setForm({
                        vehicle_code: v.vehicle_code,
                        registration_number: v.registration_number,
                        vehicle_type: v.vehicle_type,
                        manufacturer: v.manufacturer,
                        model_name: v.model_name,
                        year: v.year,
                        fuel_type: v.fuel_type,
                        fuel_capacity_liters: v.fuel_capacity_liters,
                        capacity_kg: v.capacity_kg,
                        status: v.status,
                        total_distance_km: v.total_distance_km,
                        insurance_expiry: v.insurance_expiry,
                        registration_expiry: v.registration_expiry,
                      });
                      setShowModal(true);
                    }}
                    className="px-2.5 py-1 rounded-lg bg-navy-800 text-xs text-slate-200 hover:bg-navy-700"
                  >
                    Edit
                  </button>
                  <button
                    onClick={() => handleDelete(v.id)}
                    className="p-1.5 rounded-lg bg-navy-800 text-rose-400 hover:bg-rose-500/20"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Add/Edit Modal */}
      {showModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleSave} className="w-full max-w-lg bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">{editingId ? "Edit Vehicle" : "Register New Vehicle"}</h3>
            <div className="grid grid-cols-2 gap-3">
              <input
                required
                placeholder="Vehicle ID (e.g. VH-1009)"
                value={form.vehicle_code}
                onChange={(e) => setForm({ ...form, vehicle_code: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                required
                placeholder="Registration (e.g. TS09XY1234)"
                value={form.registration_number}
                onChange={(e) => setForm({ ...form, registration_number: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                required
                placeholder="Manufacturer (e.g. Tata)"
                value={form.manufacturer}
                onChange={(e) => setForm({ ...form, manufacturer: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <input
                required
                placeholder="Model (e.g. Tata Prima)"
                value={form.model_name}
                onChange={(e) => setForm({ ...form, model_name: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
              <select
                value={form.vehicle_type}
                onChange={(e) => setForm({ ...form, vehicle_type: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              >
                <option value="HEAVY_TRUCK">Heavy Truck</option>
                <option value="DELIVERY_VAN">Delivery Van</option>
                <option value="LIGHT_TRUCK">Light Truck</option>
                <option value="CONTAINER">Container Carrier</option>
                <option value="EV_VAN">Electric Van</option>
              </select>
              <select
                value={form.fuel_type}
                onChange={(e) => setForm({ ...form, fuel_type: e.target.value })}
                className="px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              >
                <option value="DIESEL">Diesel</option>
                <option value="PETROL">Petrol</option>
                <option value="ELECTRIC">Electric</option>
                <option value="CNG">CNG</option>
              </select>
              <div>
                <label className="text-slate-400">Insurance Expiry</label>
                <input
                  type="date"
                  value={form.insurance_expiry}
                  onChange={(e) => setForm({ ...form, insurance_expiry: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
              <div>
                <label className="text-slate-400">Registration Expiry</label>
                <input
                  type="date"
                  value={form.registration_expiry}
                  onChange={(e) => setForm({ ...form, registration_expiry: e.target.value })}
                  className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-3">
              <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Save Vehicle
              </button>
            </div>
          </form>
        </div>
      )}

      {/* History Drawer Modal */}
      {historyData && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <div className="w-full max-w-2xl bg-navy-900 border border-navy-700 rounded-2xl p-6 max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-white">
                {historyData.vehicle.vehicle_code} — History & Performance
              </h3>
              <button onClick={() => setHistoryData(null)} className="text-slate-400 hover:text-white">
                ✕
              </button>
            </div>
            <div className="space-y-4 text-xs">
              <div>
                <h4 className="font-semibold text-cyan-400 mb-2">Recent Trips ({historyData.trips.length})</h4>
                {historyData.trips.map((t) => (
                  <div key={t.id} className="flex justify-between py-1.5 border-b border-navy-800">
                    <span>{t.trip_code}: {t.source_name} → {t.destination_name}</span>
                    <span className="text-emerald-400">{t.status}</span>
                  </div>
                ))}
              </div>
              <div>
                <h4 className="font-semibold text-amber-400 mb-2">Maintenance Logs ({historyData.maintenance_records.length})</h4>
                {historyData.maintenance_records.map((m) => (
                  <div key={m.id} className="flex justify-between py-1.5 border-b border-navy-800">
                    <span>{m.service_date} · {m.service_type} ({m.components_replaced})</span>
                    <span>₹{m.cost}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
