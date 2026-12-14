import React, { useEffect, useState } from "react";
import { AlertCircle, Plus, Users } from "lucide-react";
import CircularRing from "../components/CircularRing";
import api from "../services/api";

export default function DriversPage() {
  const [drivers, setDrivers] = useState([]);
  const [showModal, setShowModal] = useState(false);
  const [form, setForm] = useState({
    driver_code: "",
    full_name: "",
    phone: "",
    email: "",
    licence_number: "",
    licence_expiry: "2027-08-30",
    experience_years: 4,
  });

  const loadDrivers = async () => {
    const res = await api.get("/drivers/");
    setDrivers(res.data.results || res.data);
  };

  useEffect(() => {
    loadDrivers();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    await api.post("/drivers/", form);
    setShowModal(false);
    setForm({
      driver_code: "",
      full_name: "",
      phone: "",
      email: "",
      licence_number: "",
      licence_expiry: "2027-08-30",
      experience_years: 4,
    });
    loadDrivers();
  };

  const toggleAttendance = async (driver, nextAttendance) => {
    await api.post(`/drivers/${driver.id}/attendance/`, { attendance_status: nextAttendance });
    loadDrivers();
  };

  const expiringCount = drivers.filter((d) => d.is_licence_expiring_soon).length;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <Users className="w-6 h-6 text-cyan-400" /> Driver Management & Performance
          </h2>
          <p className="text-sm text-slate-400">
            Attendance, driving licence compliance, safety violations, and weighted efficiency scores
          </p>
        </div>
        <button
          onClick={() => setShowModal(true)}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-sm hover:bg-emerald-400"
        >
          <Plus className="w-4 h-4" /> Register Driver
        </button>
      </div>

      {expiringCount > 0 && (
        <div className="p-3.5 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center gap-2.5 text-xs text-amber-200">
          <AlertCircle className="w-4 h-4 text-amber-400 shrink-0" />
          <span>
            <b>{expiringCount}</b> driver(s) have driving licences expiring within 30 days. Review highlighted cards below.
          </span>
        </div>
      )}

      {/* Driver Performance Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
        {drivers.map((d) => (
          <div
            key={d.id}
            className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-5 flex flex-col justify-between gap-4"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <span className="text-xs font-bold text-cyan-400">{d.driver_code}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-semibold ${
                      d.status === "AVAILABLE"
                        ? "bg-emerald-500/20 text-emerald-300"
                        : d.status === "ON_TRIP"
                        ? "bg-cyan-500/20 text-cyan-300"
                        : "bg-slate-600/30 text-slate-300"
                    }`}
                  >
                    {d.status.replace("_", " ")}
                  </span>
                </div>
                <h3 className="text-base font-bold text-white mt-1">{d.full_name}</h3>
                <p className="text-xs text-slate-400">{d.phone} · {d.experience_years} yrs exp</p>
                <p className="text-xs text-slate-300 mt-1">
                  Vehicle: <span className="text-emerald-400 font-medium">{d.assigned_vehicle?.vehicle_code || "Unassigned"}</span>
                </p>
              </div>
              <CircularRing value={d.performance_score} size={72} />
            </div>

            <div className="grid grid-cols-3 gap-2 text-center bg-navy-800/70 rounded-xl p-2.5 text-xs">
              <div>
                <p className="text-slate-400 text-[10px]">Trips</p>
                <p className="font-bold text-white">{d.completed_trips}/{d.total_trips}</p>
              </div>
              <div>
                <p className="text-slate-400 text-[10px]">On-Time</p>
                <p className="font-bold text-emerald-400">{d.on_time_delivery_pct}%</p>
              </div>
              <div>
                <p className="text-slate-400 text-[10px]">Fuel Eff.</p>
                <p className="font-bold text-cyan-400">{d.fuel_efficiency_kmpl} km/l</p>
              </div>
            </div>

            <div className="flex items-center justify-between text-xs pt-2 border-t border-navy-800">
              <div>
                <span className="text-slate-400">Licence: </span>
                <span className={d.is_licence_expiring_soon ? "text-rose-400 font-semibold" : "text-slate-200"}>
                  {d.licence_expiry}
                </span>
                <p className="text-[11px] text-slate-400">
                  Violations: <b className="text-amber-300">{d.speed_violations}</b> · Idle: {d.idle_minutes}m
                </p>
              </div>
              <select
                value={d.attendance_status}
                onChange={(e) => toggleAttendance(d, e.target.value)}
                className="bg-navy-800 border border-navy-600 rounded-lg px-2 py-1 text-xs text-white"
              >
                <option value="PRESENT">Present</option>
                <option value="ON_LEAVE">On Leave</option>
                <option value="ABSENT">Absent</option>
              </select>
            </div>
          </div>
        ))}
      </div>

      {showModal && (
        <div className="fixed inset-0 bg-black/70 z-50 flex items-center justify-center p-4">
          <form onSubmit={handleCreate} className="w-full max-w-md bg-navy-900 border border-navy-700 rounded-2xl p-6 space-y-3 text-xs">
            <h3 className="text-base font-bold text-white">Register Driver</h3>
            <input
              required
              placeholder="Driver Code (e.g. DRV-009)"
              value={form.driver_code}
              onChange={(e) => setForm({ ...form, driver_code: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <input
              required
              placeholder="Full Name"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <input
              required
              placeholder="Phone"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <input
              required
              placeholder="Driving Licence Number"
              value={form.licence_number}
              onChange={(e) => setForm({ ...form, licence_number: e.target.value })}
              className="w-full px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
            />
            <div>
              <label className="text-slate-400">Licence Expiry Date</label>
              <input
                type="date"
                value={form.licence_expiry}
                onChange={(e) => setForm({ ...form, licence_expiry: e.target.value })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button type="button" onClick={() => setShowModal(false)} className="px-4 py-2 rounded-xl bg-navy-800 text-slate-300">
                Cancel
              </button>
              <button type="submit" className="px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold">
                Save Driver
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
