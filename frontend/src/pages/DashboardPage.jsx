import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  CheckCircle2,
  Cpu,
  Fuel,
  Gauge,
  MapPin,
  Play,
  Square,
  Truck,
  Users,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import CircularRing from "../components/CircularRing";
import KPICard from "../components/KPICard";
import LiveMap from "../components/LiveMap";
import { useLiveTracking } from "../hooks/useLiveTracking";
import api from "../services/api";

export default function DashboardPage() {
  const [dashboard, setDashboard] = useState(null);
  const { vehicles, alerts, trails, simulator, wsConnected, startSimulator, stopSimulator } = useLiveTracking();

  useEffect(() => {
    api.get("/analytics/dashboard/").then((res) => setDashboard(res.data)).catch(() => {});
  }, []);

  const kpis = dashboard?.kpis || {};
  const curr = dashboard?.currency_symbol || "₹";

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white tracking-tight">Fleet Overview — Real-Time Dashboard</h2>
          <p className="text-sm text-slate-400">
            Unified telematics, fuel analytics, driver scoring, and AI predictive maintenance
          </p>
        </div>
        <div className="flex items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-medium border ${
              wsConnected
                ? "bg-emerald-500/10 text-emerald-300 border-emerald-500/30"
                : "bg-amber-500/10 text-amber-300 border-amber-500/30"
            }`}
          >
            <span className={`w-2 h-2 rounded-full ${wsConnected ? "bg-emerald-400 animate-pulse" : "bg-amber-400"}`} />
            {wsConnected ? "WebSocket Live" : "Connecting WS..."}
          </span>
          {simulator.running ? (
            <button
              onClick={stopSimulator}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-rose-500/20 text-rose-300 border border-rose-500/40 hover:bg-rose-500/30"
            >
              <Square className="w-3.5 h-3.5" /> Stop Live Sim
            </button>
          ) : (
            <button
              onClick={() => startSimulator(2)}
              className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl text-xs font-semibold bg-emerald-500 text-navy-950 hover:bg-emerald-400"
            >
              <Play className="w-3.5 h-3.5" /> Start Live GPS Sim
            </button>
          )}
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <KPICard
          title="Active Fleet"
          value={`${kpis.active_vehicles ?? vehicles.filter((v) => v.status === "ACTIVE").length} / ${kpis.total_vehicles ?? vehicles.length}`}
          subtitle={`${kpis.available_drivers ?? 0} drivers available`}
          badge={`${kpis.maintenance_vehicles ?? 0} in service`}
          badgeTone="emerald"
          icon={Truck}
        />
        <KPICard
          title="Total Distance"
          value={`${Number(kpis.total_km_travelled || 0).toLocaleString()} km`}
          subtitle={`${kpis.completed_deliveries ?? 0} deliveries completed`}
          badge={`${kpis.on_time_rate ?? 100}% on-time`}
          badgeTone="cyan"
          icon={Gauge}
        />
        <KPICard
          title="Fuel Expenditure"
          value={`${curr}${Number(kpis.total_fuel_expenditure || 0).toLocaleString()}`}
          subtitle={`Avg efficiency: ${kpis.average_fuel_efficiency ?? 0} km/l`}
          badge={`${Number(kpis.total_fuel_litres || 0).toLocaleString()} L`}
          badgeTone="amber"
          icon={Fuel}
        />
        <KPICard
          title="Open Alerts & AI Risk"
          value={`${alerts.length} Open`}
          subtitle={`Maint. spend: ${curr}${Number(kpis.maintenance_expenses || 0).toLocaleString()}`}
          badge={`${alerts.filter((a) => a.severity === "CRITICAL").length} Critical`}
          badgeTone={alerts.some((a) => a.severity === "CRITICAL") ? "rose" : "emerald"}
          icon={AlertTriangle}
        />
      </div>

      {/* Live Map + Live Alerts Feed */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-5">
        <div className="xl:col-span-2 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <div className="flex items-center justify-between mb-3">
            <div className="flex items-center gap-2">
              <MapPin className="w-4 h-4 text-emerald-400" />
              <h3 className="text-sm font-semibold text-white">Live Fleet Telemetry Map</h3>
            </div>
            <Link to="/tracking" className="text-xs text-cyan-400 hover:text-cyan-300 font-medium">
              Open Full Command Center →
            </Link>
          </div>
          <LiveMap vehicles={vehicles} trails={trails} height="340px" />
        </div>

        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4 flex flex-col">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-white">Live Telematics Alerts</h3>
            <span className="text-xs text-slate-400">{alerts.length} active</span>
          </div>
          <div className="flex-1 space-y-2.5 overflow-y-auto max-h-[340px] pr-1">
            {alerts.length === 0 ? (
              <div className="h-full flex flex-col items-center justify-center text-slate-400 py-10">
                <CheckCircle2 className="w-8 h-8 text-emerald-400 mb-2" />
                <p className="text-xs">No active alerts. All vehicles nominal.</p>
              </div>
            ) : (
              alerts.slice(0, 8).map((a) => (
                <div
                  key={a.id}
                  className={`p-3 rounded-xl border ${
                    a.severity === "CRITICAL"
                      ? "bg-rose-500/10 border-rose-500/30"
                      : "bg-amber-500/10 border-amber-500/25"
                  }`}
                >
                  <div className="flex items-center justify-between text-xs font-semibold">
                    <span className={a.severity === "CRITICAL" ? "text-rose-300" : "text-amber-300"}>
                      {a.alert_type.replaceAll("_", " ")}
                    </span>
                    <span className="text-slate-300">{a.vehicle_code}</span>
                  </div>
                  <p className="mt-1 text-xs text-slate-300">{a.message}</p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Charts Row: Monthly Expenditure + Vehicle Status + Driver Efficiency Rings */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
        <div className="lg:col-span-2 bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-4">Monthly Fuel & Maintenance Expenditure ({curr})</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={dashboard?.monthly_expenditure || []}>
                <defs>
                  <linearGradient id="fuelGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#10b981" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="#10b981" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="maintGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.4} />
                    <stop offset="95%" stopColor="#06b6d4" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis dataKey="month" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip
                  contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }}
                />
                <Area type="monotone" dataKey="fuel_cost" name="Fuel Cost" stroke="#10b981" fill="url(#fuelGrad)" strokeWidth={2.5} />
                <Area type="monotone" dataKey="maintenance_cost" name="Maintenance Cost" stroke="#06b6d4" fill="url(#maintGrad)" strokeWidth={2} />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-2">Vehicle Utilization</h3>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={dashboard?.vehicle_utilization || []}
                  dataKey="value"
                  nameKey="name"
                  innerRadius={52}
                  outerRadius={76}
                  paddingAngle={4}
                >
                  {(dashboard?.vehicle_utilization || []).map((entry, idx) => (
                    <Cell key={idx} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <div className="grid grid-cols-2 gap-2 text-xs">
            {(dashboard?.vehicle_utilization || []).map((u) => (
              <div key={u.name} className="flex items-center justify-between px-2 py-1 rounded-lg bg-navy-800/60">
                <span className="flex items-center gap-1.5 text-slate-300">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: u.color }} />
                  {u.name}
                </span>
                <span className="font-semibold text-white">{u.value}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bottom Row: Top Driver Efficiency Rings + Predictive Maintenance Watchlist */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Users className="w-4 h-4 text-cyan-400" />
              <h3 className="text-sm font-semibold text-white">Top Driver Efficiency Scores</h3>
            </div>
            <Link to="/drivers" className="text-xs text-cyan-400 hover:underline">
              All Drivers →
            </Link>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
            {(dashboard?.driver_comparison || []).slice(0, 4).map((d) => (
              <CircularRing
                key={d.driver_code}
                value={d.performance_score}
                label={d.full_name}
                sublabel={`${d.fuel_efficiency_kmpl} km/l`}
              />
            ))}
          </div>
        </div>

        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-5">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-2">
              <Cpu className="w-4 h-4 text-amber-400" />
              <h3 className="text-sm font-semibold text-white">AI Predictive Maintenance Watchlist</h3>
            </div>
            <Link to="/maintenance" className="text-xs text-cyan-400 hover:underline">
              ML Diagnostics →
            </Link>
          </div>
          <div className="space-y-2.5">
            {(dashboard?.high_risk_vehicles || []).slice(0, 4).map((hv) => (
              <div
                key={hv.vehicle_code}
                className="flex items-center justify-between gap-3 p-3 rounded-xl bg-navy-800/80 border border-navy-700"
              >
                <div className="min-w-0">
                  <p className="text-xs font-bold text-white">
                    {hv.vehicle_code} · <span className="text-slate-400 font-normal">{hv.model_name}</span>
                  </p>
                  <p className="text-[11px] text-slate-400 truncate mt-0.5">{hv.recommendation}</p>
                </div>
                <span
                  className={`shrink-0 px-2.5 py-1 rounded-full text-[11px] font-bold ${
                    hv.risk_level === "HIGH"
                      ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                      : "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                  }`}
                >
                  {hv.risk_level} ({hv.risk_score})
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
