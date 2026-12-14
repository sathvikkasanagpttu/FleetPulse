import React from "react";

export default function KPICard({ title, value, subtitle, badge, badgeTone = "emerald", icon: Icon }) {
  const badgeClasses = {
    emerald: "bg-emerald-500/15 text-emerald-400 border-emerald-500/30",
    cyan: "bg-cyan-500/15 text-cyan-400 border-cyan-500/30",
    amber: "bg-amber-500/15 text-amber-400 border-amber-500/30",
    rose: "bg-rose-500/15 text-rose-400 border-rose-500/30",
  };

  return (
    <div className="bg-navy-900/90 border border-navy-700/80 rounded-2xl p-4 shadow-lg shadow-black/25 hover:border-cyan-500/40 transition-colors">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{title}</p>
          <p className="mt-1.5 text-2xl font-bold text-white tracking-tight">{value}</p>
        </div>
        {Icon && (
          <div className="p-2.5 rounded-xl bg-navy-800 border border-navy-700 text-cyan-400">
            <Icon className="w-5 h-5" />
          </div>
        )}
      </div>
      {(subtitle || badge) && (
        <div className="mt-3 flex items-center justify-between gap-2 flex-wrap">
          {subtitle && <span className="text-xs text-slate-400">{subtitle}</span>}
          {badge && (
            <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border shrink-0 ${badgeClasses[badgeTone] || badgeClasses.emerald}`}>
              {badge}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
