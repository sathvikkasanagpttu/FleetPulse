import React, { useEffect, useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import api from "../services/api";

export default function ReportsPage() {
  const [report, setReport] = useState(null);
  const [downloading, setDownloading] = useState("");

  useEffect(() => {
    api.get("/reports/monthly/").then((res) => setReport(res.data));
  }, []);

  const downloadFile = async (endpoint, filename) => {
    setDownloading(filename);
    try {
      const res = await api.get(endpoint, { responseType: "blob" });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement("a");
      link.href = url;
      link.setAttribute("download", filename);
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);
    } finally {
      setDownloading("");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-2xl font-bold text-white flex items-center gap-2">
            <FileSpreadsheet className="w-6 h-6 text-emerald-400" /> Executive Analytics & Reports
          </h2>
          <p className="text-sm text-slate-400">
            Generate automated monthly fleet reports and export to Excel (.xlsx) or PDF
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => downloadFile("/reports/export/excel/", "FleetPulse_Report.xlsx")}
            disabled={downloading === "FleetPulse_Report.xlsx"}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500 text-navy-950 font-semibold text-xs hover:bg-emerald-400"
          >
            <Download className="w-4 h-4" />
            {downloading === "FleetPulse_Report.xlsx" ? "Exporting..." : "Export Excel (.xlsx)"}
          </button>
          <button
            onClick={() => downloadFile("/reports/export/pdf/", "FleetPulse_Report.pdf")}
            disabled={downloading === "FleetPulse_Report.pdf"}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-cyan-500 text-navy-950 font-semibold text-xs hover:bg-cyan-400"
          >
            <FileText className="w-4 h-4" />
            {downloading === "FleetPulse_Report.pdf" ? "Exporting..." : "Export PDF (.pdf)"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-4">Distance Travelled by Vehicle (km)</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report?.vehicle_metrics || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis dataKey="vehicle_code" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
                <Bar dataKey="total_distance_km" name="Total Distance (km)" fill="#06b6d4" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4">
          <h3 className="text-sm font-semibold text-white mb-4">Driver Performance Comparison</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={report?.driver_comparison || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#18243d" />
                <XAxis dataKey="driver_code" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} domain={[0, 100]} />
                <Tooltip contentStyle={{ backgroundColor: "#111a2e", borderColor: "#223254", borderRadius: 12 }} />
                <Bar dataKey="performance_score" name="Score (%)" fill="#10b981" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Vehicle Financial Summary Table */}
      <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="bg-navy-800/80 text-xs uppercase text-slate-400 border-b border-navy-700">
            <tr>
              <th className="px-4 py-3">Vehicle</th>
              <th className="px-4 py-3">Model</th>
              <th className="px-4 py-3">Trips</th>
              <th className="px-4 py-3">Distance</th>
              <th className="px-4 py-3">Fuel Cost</th>
              <th className="px-4 py-3">Maintenance Cost</th>
              <th className="px-4 py-3">AI Risk</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-800">
            {(report?.vehicle_metrics || []).map((vm) => (
              <tr key={vm.vehicle_code} className="hover:bg-navy-800/40">
                <td className="px-4 py-3 font-bold text-cyan-400">{vm.vehicle_code}</td>
                <td className="px-4 py-3 text-slate-200">{vm.model_name}</td>
                <td className="px-4 py-3 text-slate-300">{vm.trip_count}</td>
                <td className="px-4 py-3 text-slate-200">{Number(vm.total_distance_km).toLocaleString()} km</td>
                <td className="px-4 py-3 text-amber-300">₹{Number(vm.fuel_cost).toLocaleString()}</td>
                <td className="px-4 py-3 text-cyan-300">₹{Number(vm.maintenance_cost).toLocaleString()}</td>
                <td className="px-4 py-3">
                  <span
                    className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                      vm.risk_level === "HIGH"
                        ? "bg-rose-500/20 text-rose-300"
                        : vm.risk_level === "MEDIUM"
                        ? "bg-amber-500/20 text-amber-300"
                        : "bg-emerald-500/20 text-emerald-300"
                    }`}
                  >
                    {vm.risk_level} ({vm.risk_score})
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
