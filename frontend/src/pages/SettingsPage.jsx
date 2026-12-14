import React, { useEffect, useState } from "react";
import { Save, Settings, Shield } from "lucide-react";
import { useAuth } from "../hooks/useAuth";
import api from "../services/api";

export default function SettingsPage() {
  const { user } = useAuth();
  const [settings, setSettings] = useState(null);
  const [users, setUsers] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    api.get("/auth/settings/").then((res) => setSettings(res.data));
    api.get("/auth/audit-logs/").then((res) => setAuditLogs(res.data.results || res.data)).catch(() => {});
    if (user?.role === "SUPER_ADMIN") {
      api.get("/auth/users/").then((res) => setUsers(res.data.results || res.data)).catch(() => {});
    }
  }, [user]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSavedMsg("");
    await api.put("/auth/settings/", settings);
    setSavedMsg("Organization settings updated!");
  };

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold text-white flex items-center gap-2">
          <Settings className="w-6 h-6 text-cyan-400" /> System Configuration & Security
        </h2>
        <p className="text-sm text-slate-400">Telematics alert thresholds, user RBAC accounts, and audit logs</p>
      </div>

      {settings && (
        <form onSubmit={handleSave} className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-6 space-y-4">
          <h3 className="text-sm font-bold text-white">Company & Telematics Thresholds</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
            <div>
              <label className="text-slate-400">Company Name</label>
              <input
                value={settings.company_name}
                onChange={(e) => setSettings({ ...settings, company_name: e.target.value })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Speed Limit Alert (km/h)</label>
              <input
                type="number"
                value={settings.speed_limit_kmh}
                onChange={(e) => setSettings({ ...settings, speed_limit_kmh: Number(e.target.value) })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Fuel Anomaly Drop Threshold (%)</label>
              <input
                type="number"
                value={settings.fuel_anomaly_threshold_pct}
                onChange={(e) => setSettings({ ...settings, fuel_anomaly_threshold_pct: Number(e.target.value) })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Maintenance Interval (km)</label>
              <input
                type="number"
                value={settings.maintenance_interval_km}
                onChange={(e) => setSettings({ ...settings, maintenance_interval_km: Number(e.target.value) })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">Route Deviation Alert (meters)</label>
              <input
                type="number"
                value={settings.route_deviation_meters}
                onChange={(e) => setSettings({ ...settings, route_deviation_meters: Number(e.target.value) })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
            <div>
              <label className="text-slate-400">GPS Retention Policy (days)</label>
              <input
                type="number"
                value={settings.gps_retention_days}
                onChange={(e) => setSettings({ ...settings, gps_retention_days: Number(e.target.value) })}
                className="w-full mt-1 px-3 py-2 rounded-xl bg-navy-800 border border-navy-600 text-white"
              />
            </div>
          </div>

          <div className="flex items-center justify-between pt-2">
            {savedMsg ? <span className="text-xs text-emerald-400">{savedMsg}</span> : <span />}
            {user?.role === "SUPER_ADMIN" && (
              <button
                type="submit"
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-xs hover:bg-emerald-400"
              >
                <Save className="w-4 h-4" /> Save Settings
              </button>
            )}
          </div>
        </form>
      )}

      {users.length > 0 && (
        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
          <div className="px-4 py-3 border-b border-navy-800 flex items-center gap-2">
            <Shield className="w-4 h-4 text-emerald-400" />
            <h3 className="text-sm font-semibold text-white">Platform Users & Roles</h3>
          </div>
          <table className="w-full text-left text-xs">
            <thead className="bg-navy-800/80 text-slate-400 uppercase">
              <tr>
                <th className="px-4 py-2.5">Username</th>
                <th className="px-4 py-2.5">Name</th>
                <th className="px-4 py-2.5">Role</th>
                <th className="px-4 py-2.5">Email</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-800">
              {users.map((u) => (
                <tr key={u.id}>
                  <td className="px-4 py-2.5 font-semibold text-cyan-400">{u.username}</td>
                  <td className="px-4 py-2.5 text-white">{u.full_name}</td>
                  <td className="px-4 py-2.5 text-emerald-300">{u.role}</td>
                  <td className="px-4 py-2.5 text-slate-400">{u.email}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <div className="px-4 py-3 border-b border-navy-800">
          <h3 className="text-sm font-semibold text-white">Recent Audit Trail</h3>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="bg-navy-800/80 text-slate-400 uppercase">
            <tr>
              <th className="px-4 py-2.5">Timestamp</th>
              <th className="px-4 py-2.5">Actor</th>
              <th className="px-4 py-2.5">Action</th>
              <th className="px-4 py-2.5">Entity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {auditLogs.slice(0, 12).map((log) => (
              <tr key={log.id}>
                <td className="px-4 py-2 text-slate-400">{new Date(log.created_at).toLocaleString()}</td>
                <td className="px-4 py-2 text-cyan-300">{log.actor_username}</td>
                <td className="px-4 py-2 font-semibold text-white">{log.action}</td>
                <td className="px-4 py-2 text-slate-300">{log.entity_type} #{log.entity_id}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
