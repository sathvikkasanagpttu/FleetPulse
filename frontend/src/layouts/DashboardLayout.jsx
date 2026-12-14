import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Activity,
  BarChart3,
  Cpu,
  FileSpreadsheet,
  Fuel,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  Navigation,
  Route,
  Settings,
  Truck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../hooks/useAuth";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "DRIVER", "ANALYST"] },
  { to: "/tracking", label: "Live Tracking", icon: MapPin, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "DRIVER", "ANALYST"] },
  { to: "/vehicles", label: "Vehicles", icon: Truck, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "ANALYST"] },
  { to: "/drivers", label: "Drivers", icon: Users, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "ANALYST"] },
  { to: "/trips", label: "Trips", icon: Navigation, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "DRIVER", "ANALYST"] },
  { to: "/fuel", label: "Fuel Analytics", icon: Fuel, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "DRIVER", "ANALYST"] },
  { to: "/routes", label: "Route Optimization", icon: Route, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "ANALYST"] },
  { to: "/maintenance", label: "AI Maintenance", icon: Cpu, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "DRIVER", "ANALYST"] },
  { to: "/reports", label: "Reports", icon: FileSpreadsheet, roles: ["SUPER_ADMIN", "FLEET_MANAGER", "ANALYST"] },
  { to: "/settings", label: "Settings", icon: Settings, roles: ["SUPER_ADMIN", "FLEET_MANAGER"] },
];

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const visibleNav = NAV_ITEMS.filter((item) => !user?.role || item.roles.includes(user.role));

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-navy-950 text-slate-100 flex">
      {/* Mobile overlay */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 bg-black/60 z-30 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed lg:static inset-y-0 left-0 z-40 w-64 bg-navy-900 border-r border-navy-800 flex flex-col transition-transform duration-200 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full lg:translate-x-0"
        }`}
      >
        <div className="h-16 px-5 flex items-center justify-between border-b border-navy-800">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-emerald-400 to-cyan-500 flex items-center justify-center shadow-lg shadow-emerald-500/20">
              <Activity className="w-5 h-5 text-navy-950 font-bold" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white">FleetPulse</h1>
              <p className="text-[10px] uppercase tracking-widest text-emerald-400">Intelligent Telematics</p>
            </div>
          </div>
          <button onClick={() => setSidebarOpen(false)} className="lg:hidden text-slate-400 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 px-3 py-4 space-y-1 overflow-y-auto">
          {visibleNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={() => setSidebarOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all ${
                    isActive
                      ? "bg-gradient-to-r from-emerald-500/20 to-cyan-500/10 text-emerald-300 border border-emerald-500/30 shadow-sm"
                      : "text-slate-400 hover:text-slate-100 hover:bg-navy-800/70"
                  }`
                }
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="p-4 border-t border-navy-800 bg-navy-900/60">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-cyan-500/20 border border-cyan-500/40 flex items-center justify-center text-xs font-bold text-cyan-300">
              {user?.avatar_initials || "FP"}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-white truncate">{user?.full_name || user?.username}</p>
              <p className="text-[11px] text-emerald-400 truncate">{user?.role?.replace("_", " ")}</p>
            </div>
            <button
              onClick={handleLogout}
              title="Logout"
              className="p-2 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-navy-800 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="h-16 px-4 lg:px-6 bg-navy-900/80 backdrop-blur border-b border-navy-800 flex items-center justify-between sticky top-0 z-20">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-2 rounded-lg text-slate-300 hover:bg-navy-800"
            >
              <Menu className="w-5 h-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-400">
              <BarChart3 className="w-4 h-4 text-cyan-400" />
              <span>AI + Real-Time Telematics Operations Center</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              Platform Online
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 overflow-x-hidden">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
