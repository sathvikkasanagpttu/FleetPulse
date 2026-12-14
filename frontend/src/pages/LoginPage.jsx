import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { Activity, Lock, ShieldCheck, User } from "lucide-react";
import { useAuth } from "../hooks/useAuth";

const DEMO_ROLES = [
  { label: "Super Admin", username: "admin", password: "Password@123" },
  { label: "Fleet Manager", username: "manager", password: "Password@123" },
  { label: "Driver", username: "driver1", password: "Password@123" },
  { label: "Analyst", username: "analyst", password: "Password@123" },
];

export default function LoginPage() {
  const { login, loading } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("manager");
  const [password, setPassword] = useState("Password@123");
  const [error, setError] = useState("");

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await login(username, password);
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.detail || "Invalid credentials. Try demo accounts below.");
    }
  };

  return (
    <div className="min-h-screen bg-navy-950 flex items-center justify-center p-4 relative overflow-hidden">
      {/* Background radial glow */}
      <div className="absolute -top-40 -left-40 w-96 h-96 bg-emerald-500/15 rounded-full blur-3xl pointer-events-none" />
      <div className="absolute -bottom-40 -right-40 w-96 h-96 bg-cyan-500/15 rounded-full blur-3xl pointer-events-none" />

      <div className="w-full max-w-md bg-navy-900/95 border border-navy-700 rounded-3xl p-8 shadow-2xl shadow-black/60 relative z-10">
        <div className="flex items-center gap-3 mb-6">
          <div className="w-11 h-11 rounded-2xl bg-gradient-to-br from-emerald-400 to-cyan-500 flex items-center justify-center shadow-lg shadow-emerald-500/20">
            <Activity className="w-6 h-6 text-navy-950" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-white tracking-tight">FleetPulse</h1>
            <p className="text-xs text-slate-400">Intelligent Fleet & Telematics Platform</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 p-3 rounded-xl bg-rose-500/15 border border-rose-500/30 text-xs text-rose-300">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Username</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                required
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-navy-800 border border-navy-600 text-sm text-white focus:outline-none focus:border-cyan-400"
                placeholder="Enter username"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
                className="w-full pl-10 pr-4 py-2.5 rounded-xl bg-navy-800 border border-navy-600 text-sm text-white focus:outline-none focus:border-cyan-400"
                placeholder="••••••••"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-500 text-navy-950 font-semibold text-sm hover:opacity-95 transition-opacity disabled:opacity-60"
          >
            {loading ? "Signing in..." : "Sign In to FleetPulse"}
          </button>
        </form>

        <div className="mt-6 pt-5 border-t border-navy-800">
          <div className="flex items-center gap-1.5 text-xs text-slate-400 mb-3">
            <ShieldCheck className="w-4 h-4 text-emerald-400" />
            <span>Quick-fill Demo Role Credentials</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {DEMO_ROLES.map((r) => (
              <button
                key={r.username}
                type="button"
                onClick={() => {
                  setUsername(r.username);
                  setPassword(r.password);
                }}
                className="px-3 py-2 rounded-xl bg-navy-800/80 hover:bg-navy-700 border border-navy-700 text-left transition-colors"
              >
                <div className="text-xs font-semibold text-slate-200">{r.label}</div>
                <div className="text-[11px] text-cyan-400">{r.username}</div>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
