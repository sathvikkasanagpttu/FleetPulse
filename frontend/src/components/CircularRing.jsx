import React from "react";

export default function CircularRing({ value = 0, label, sublabel, size = 78 }) {
  const strokeWidth = 6;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const clamped = Math.max(0, Math.min(100, Number(value) || 0));
  const offset = circumference - (clamped / 100) * circumference;

  const color =
    clamped >= 85 ? "#10b981" : clamped >= 65 ? "#06b6d4" : clamped >= 45 ? "#f59e0b" : "#f43f5e";

  return (
    <div className="flex flex-col items-center text-center">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="transparent"
            stroke="#18243d"
            strokeWidth={strokeWidth}
          />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="transparent"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            strokeLinecap="round"
            className="transition-all duration-500"
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="text-sm font-bold text-white">{Math.round(clamped)}%</span>
        </div>
      </div>
      {label && <p className="mt-2 text-xs font-semibold text-slate-200 truncate max-w-[100px]">{label}</p>}
      {sublabel && <p className="text-[11px] text-slate-400">{sublabel}</p>}
    </div>
  );
}
