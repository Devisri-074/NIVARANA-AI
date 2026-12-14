import React, { useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowRight,
  Bell,
  Box,
  CheckCircle2,
  Cpu,
  Database,
  GitBranch,
  Layers,
  ShieldAlert,
  Sparkles,
  TrendingUp,
  Wrench,
  Zap,
} from 'lucide-react';
import {
  Area,
  CartesianGrid,
  ComposedChart,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

function sevBadge(sev) {
  if (sev === 'Critical') return 'bg-rose-50 text-rose-700 border-rose-200';
  if (sev === 'High') return 'bg-amber-50 text-amber-700 border-amber-200';
  if (sev === 'Medium') return 'bg-yellow-50 text-yellow-700 border-yellow-200';
  return 'bg-blue-50 text-blue-700 border-blue-200';
}

function healthRingColor(health) {
  if (health >= 75) {
    return {
      bg: 'bg-emerald-50',
      text: 'text-emerald-700',
      border: 'border-emerald-400',
      pulse: false,
    };
  }
  if (health >= 50) {
    return {
      bg: 'bg-amber-50',
      text: 'text-amber-700',
      border: 'border-amber-400',
      pulse: false,
    };
  }
  return {
    bg: 'bg-rose-50',
    text: 'text-rose-700',
    border: 'border-rose-500',
    pulse: true,
  };
}

const FLOOR_SLOTS = [
  { x: '25%', y: '56%' },
  { x: '48%', y: '27%' },
  { x: '67%', y: '45%' },
  { x: '75%', y: '70%' },
  { x: '43%', y: '74%' },
];

export default function OverviewScreen({ overview, machines = [], alertsData, role, onNavigate, searchQuery = '' }) {
  const [selectedAssetId, setSelectedAssetId] = useState(machines[0]?.machine_id || 'M-101');

  React.useEffect(() => {
    if (machines.length && !machines.some((m) => m.machine_id === selectedAssetId)) {
      setSelectedAssetId(machines[0].machine_id);
    }
  }, [machines, selectedAssetId]);

  const allAlerts = alertsData?.alerts || [];
  const openAlerts = allAlerts.filter((a) => a.status !== 'Resolved');
  const auditLogs = alertsData?.audit_logs || [];

  const filteredAlerts = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return openAlerts;
    return openAlerts.filter(
      (a) =>
        a.title.toLowerCase().includes(q) ||
        (a.machine_id || '').toLowerCase().includes(q) ||
        a.production_line.toLowerCase().includes(q)
    );
  }, [openAlerts, searchQuery]);

  const severityCounts = useMemo(() => {
    const counts = { Critical: 0, High: 0, Medium: 0, Low: 0 };
    for (const a of openAlerts) {
      if (counts[a.severity] !== undefined) counts[a.severity] += 1;
    }
    return counts;
  }, [openAlerts]);

  const selectedMachine = useMemo(
    () => machines.find((m) => m.machine_id === selectedAssetId) || machines[0],
    [machines, selectedAssetId]
  );

  const forecastData = useMemo(() => {
    if (!selectedMachine?.history?.length) return [];
    const hist = selectedMachine.history.slice(-8);
    const points = hist.map((pt, idx) => ({
      time: pt.time,
      actual: pt.vibration,
      predicted: idx === hist.length - 1 ? pt.vibration : null,
      ciBand: idx === hist.length - 1 ? [pt.vibration, pt.vibration] : null,
    }));

    const lastVib = hist[hist.length - 1].vibration;
    const risk = selectedMachine.prediction?.risk_score ?? 20;
    const slope = risk >= 70 ? 0.55 : risk >= 45 ? 0.25 : 0.05;

    ['+2h', '+4h', '+6h', '+8h'].forEach((label, i) => {
      const step = i + 1;
      const predVal = Number(Math.min(11.5, lastVib + slope * step).toFixed(2));
      const spread = Number((0.45 * step).toFixed(2));
      points.push({
        time: label,
        actual: null,
        predicted: predVal,
        ciBand: [Number(Math.max(0.5, predVal - spread).toFixed(2)), Number((predVal + spread).toFixed(2))],
      });
    });

    return points;
  }, [selectedMachine]);

  if (!overview) return null;

  const plantHealthScore = Math.max(0, Math.round(100 - overview.overall_plant_risk));
  const nowLabel = selectedMachine?.history?.slice(-1)[0]?.time;
  const totalOpen = Math.max(1, openAlerts.length);

  const floorPositions = machines.slice(0, 5).map((m, idx) => ({
    id: m.machine_id,
    x: FLOOR_SLOTS[idx].x,
    y: FLOOR_SLOTS[idx].y,
    label: `${m.machine_id} ${m.machine_name.split(' ')[0]}`,
  }));

  const topPred = selectedMachine?.prediction;
  const topMachineAlert = openAlerts.find((a) => a.machine_id) || openAlerts[0];
  const standbyMachine = machines.find((m) => m.status === 'Available') || machines[1];
  const nonMachineAlert = openAlerts.find((a) => a.category !== 'Machine Downtime');

  return (
    <div className="space-y-4">
      {/* Row 1: 5 Polished KPI Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {/* Card 1 */}
        <div className="group relative overflow-hidden rounded-2xl bg-sky-50/75 backdrop-blur-md border border-sky-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-blue-500 to-sky-400" />
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Assets Monitored</p>
              <p className="mt-1.5 text-2xl font-extrabold text-slate-900 tabular-nums">{overview.machine_count}</p>
              <p className="mt-1 text-xs font-semibold text-emerald-600">
                ↑ {overview.machine_availability_pct}% operational
              </p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-blue-50 border border-blue-100 flex items-center justify-center text-blue-600 group-hover:scale-105 transition-transform">
              <Box className="w-5 h-5" />
            </div>
          </div>
        </div>

        {/* Card 2 */}
        <div className="group relative overflow-hidden rounded-2xl bg-rose-50/75 backdrop-blur-md border border-rose-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-rose-500 to-pink-400" />
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Current Alerts</p>
              <p className="mt-1.5 text-2xl font-extrabold text-slate-900 tabular-nums">{overview.active_alerts}</p>
              <p className="mt-1 text-xs font-semibold text-rose-600">
                ↑ {overview.critical_disruptions} high / critical
              </p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-rose-50 border border-rose-100 flex items-center justify-center text-rose-600 group-hover:scale-105 transition-transform">
              <Bell className="w-5 h-5" />
            </div>
          </div>
        </div>

        {/* Card 3 */}
        <div className="group relative overflow-hidden rounded-2xl bg-indigo-50/75 backdrop-blur-md border border-indigo-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-indigo-500 to-violet-400" />
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Production Output</p>
              <div className="mt-1.5 flex items-baseline gap-1.5 tabular-nums">
                <span className="text-2xl font-extrabold text-slate-900">{overview.total_actual.toLocaleString()}</span>
                <span className="text-xs font-medium text-slate-400">/ {overview.total_target.toLocaleString()}</span>
              </div>
              <p className="mt-1 text-xs font-semibold text-indigo-600">
                {overview.completion_pct}% daily target
              </p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-indigo-50 border border-indigo-100 flex items-center justify-center text-indigo-600 group-hover:scale-105 transition-transform">
              <Activity className="w-5 h-5" />
            </div>
          </div>
        </div>

        {/* Card 4: Real OEE Pillar */}
        <div className="group relative overflow-hidden rounded-2xl bg-emerald-50/75 backdrop-blur-md border border-emerald-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-emerald-500 to-teal-400" />
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Plant OEE (A×P×Q)</p>
              <p className="mt-1.5 text-2xl font-extrabold text-slate-900 tabular-nums">
                {overview.oee_summary?.oee ?? overview.completion_pct}%
              </p>
              <p className="mt-1 text-[11px] font-semibold text-emerald-600 tabular-nums">
                A {overview.oee_summary?.availability ?? 98}% · P {overview.oee_summary?.performance ?? 90}% · Q {overview.oee_summary?.quality ?? 96}%
              </p>
            </div>
            <div className="relative w-11 h-11 flex items-center justify-center">
              <svg className="w-11 h-11 -rotate-90" viewBox="0 0 36 36">
                <circle cx="18" cy="18" r="15" fill="none" stroke="#e2e8f0" strokeWidth="3.5" />
                <circle
                  cx="18"
                  cy="18"
                  r="15"
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="3.5"
                  strokeDasharray={`${Math.round(((overview.oee_summary?.oee ?? overview.completion_pct) / 100) * 94)} 94`}
                  strokeLinecap="round"
                />
              </svg>
            </div>
          </div>
        </div>

        {/* Card 5 */}
        <div className="group relative overflow-hidden rounded-2xl bg-amber-50/75 backdrop-blur-md border border-amber-200/80 p-4 shadow-sm hover:shadow-md hover:-translate-y-0.5 transition-all">
          <div className="absolute top-0 inset-x-0 h-1 bg-gradient-to-r from-amber-500 to-orange-400" />
          <div className="flex items-start justify-between">
            <div>
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Overall Plant Risk</p>
              <div className="mt-1.5 flex items-baseline gap-1 tabular-nums">
                <span className="text-2xl font-extrabold text-slate-900">{overview.overall_plant_risk}</span>
                <span className="text-xs font-medium text-slate-400">/ 100</span>
              </div>
              <p className="mt-1 text-xs font-semibold text-amber-600">
                Probability × Impact
              </p>
            </div>
            <div className="w-10 h-10 rounded-xl bg-amber-50 border border-amber-100 flex items-center justify-center text-amber-600 group-hover:scale-105 transition-transform">
              <Zap className="w-5 h-5" />
            </div>
          </div>
        </div>
      </div>

      {/* Main Dashboard Grid */}
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-4">
        {/* Left + Center 9 Columns */}
        <div className="xl:col-span-9 space-y-4">
          {/* Middle Row */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            {/* 3D Isometric Digital Twin Asset Health Overview */}
            <div className="md:col-span-5 rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm flex flex-col justify-between">
              <div className="flex items-center justify-between mb-2.5">
                <div className="flex items-center gap-2">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                    Asset Health Overview
                  </h2>
                  <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded-full bg-emerald-50 text-emerald-700 text-[10px] font-semibold border border-emerald-200">
                    <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 animate-pulse" />
                    Twin Live
                  </span>
                </div>
                <span className="text-[11px] text-slate-400">Click node</span>
              </div>

              {/* 3D Extruded Isometric Factory Canvas */}
              <div className="relative h-56 rounded-xl bg-gradient-to-br from-sky-50/70 via-white to-indigo-50/70 border border-slate-200/80 overflow-hidden shadow-inner">
                <svg className="absolute inset-0 w-full h-full" viewBox="0 0 420 230" preserveAspectRatio="none">
                  <defs>
                    <pattern id="isoGridPro" width="22" height="22" patternUnits="userSpaceOnUse">
                      <path d="M 22 0 L 0 0 0 22" fill="none" stroke="#e2e8f0" strokeWidth="0.7" />
                    </pattern>
                    <linearGradient id="floorGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                      <stop offset="0%" stopColor="#ffffff" />
                      <stop offset="100%" stopColor="#f1f5f9" />
                    </linearGradient>
                  </defs>
                  <rect width="420" height="230" fill="url(#isoGridPro)" />

                  {/* 3D Extruded Floor Slab */}
                  <polygon points="210,198 378,112 378,120 210,206" fill="#cbd5e1" />
                  <polygon points="42,112 210,198 210,206 42,120" fill="#94a3b8" opacity="0.45" />
                  <polygon
                    points="210,26 378,112 210,198 42,112"
                    fill="url(#floorGrad)"
                    stroke="#cbd5e1"
                    strokeWidth="1.5"
                  />

                  {/* Animated Material Flow Conveyor Paths */}
                  <line
                    x1="108"
                    y1="126"
                    x2="202"
                    y2="68"
                    stroke="#3b82f6"
                    strokeWidth="2.5"
                    strokeDasharray="6 6"
                    className="animate-flow-dash"
                    opacity="0.65"
                  />
                  <line
                    x1="184"
                    y1="164"
                    x2="282"
                    y2="104"
                    stroke="#6366f1"
                    strokeWidth="2.5"
                    strokeDasharray="6 6"
                    className="animate-flow-dash"
                    opacity="0.65"
                  />
                  <line
                    x1="282"
                    y1="104"
                    x2="318"
                    y2="152"
                    stroke="#14b8a6"
                    strokeWidth="2.5"
                    strokeDasharray="6 6"
                    className="animate-flow-dash"
                    opacity="0.65"
                  />

                  {/* 3D Isometric Machine Cubes */}
                  {[
                    { cx: 105, cy: 124, top: '#fee2e2', left: '#fca5a5', right: '#fecaca' },
                    { cx: 202, cy: 64, top: '#d1fae5', left: '#6ee7b7', right: '#a7f3d0' },
                    { cx: 280, cy: 102, top: '#fef3c7', left: '#fcd34d', right: '#fde68a' },
                    { cx: 316, cy: 152, top: '#d1fae5', left: '#6ee7b7', right: '#a7f3d0' },
                    { cx: 182, cy: 162, top: '#e0e7ff', left: '#a5b4fc', right: '#c7d2fe' },
                  ].map((b, idx) => (
                    <g key={idx}>
                      <polygon
                        points={`${b.cx},${b.cy - 12} ${b.cx + 22},${b.cy} ${b.cx},${b.cy + 12} ${b.cx - 22},${b.cy}`}
                        fill={b.top}
                        stroke="#94a3b8"
                        strokeWidth="0.8"
                      />
                      <polygon
                        points={`${b.cx - 22},${b.cy} ${b.cx},${b.cy + 12} ${b.cx},${b.cy + 22} ${b.cx - 22},${b.cy + 10}`}
                        fill={b.left}
                        stroke="#94a3b8"
                        strokeWidth="0.8"
                      />
                      <polygon
                        points={`${b.cx},${b.cy + 12} ${b.cx + 22},${b.cy} ${b.cx + 22},${b.cy + 10} ${b.cx},${b.cy + 22}`}
                        fill={b.right}
                        stroke="#94a3b8"
                        strokeWidth="0.8"
                      />
                    </g>
                  ))}
                </svg>

                {/* Interactive Health Badges */}
                {floorPositions.map((pos) => {
                  const m = machines.find((item) => item.machine_id === pos.id);
                  const risk = m?.prediction?.risk_score ?? 15;
                  const health = Math.max(8, Math.round(100 - risk));
                  const style = healthRingColor(health);
                  const active = selectedAssetId === pos.id;
                  return (
                    <button
                      key={pos.id}
                      onClick={() => setSelectedAssetId(pos.id)}
                      style={{ left: pos.x, top: pos.y }}
                      className={`-translate-x-1/2 -translate-y-1/2 absolute group flex flex-col items-center transition-transform ${
                        active ? 'scale-110 z-10' : 'hover:scale-105'
                      }`}
                    >
                      <span className="relative flex items-center justify-center">
                        {style.pulse && (
                          <span className="absolute inline-flex h-10 w-10 rounded-full bg-rose-400 opacity-35 animate-ping" />
                        )}
                        <span
                          className={`relative w-9 h-9 rounded-full border-2 ${style.border} ${style.bg} ${style.text} shadow-md flex items-center justify-center text-xs font-extrabold tabular-nums ${
                            active ? 'ring-2 ring-blue-600 ring-offset-1' : ''
                          }`}
                        >
                          {health}
                        </span>
                      </span>
                      <span className="mt-1 px-2 py-0.5 rounded-md bg-white/95 border border-slate-200 text-[10px] font-bold text-slate-700 shadow-sm whitespace-nowrap">
                        {pos.label}
                      </span>
                    </button>
                  );
                })}
              </div>

              <button
                onClick={() => onNavigate('intelligence')}
                className="mt-3 text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
              >
                View all assets <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>

            {/* Alert Summary with Proportional Stacked Bar */}
            <div className="md:col-span-3 rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">Alert Summary</h2>
                  <button
                    onClick={() => onNavigate('risks')}
                    className="text-xs font-semibold text-blue-600 hover:text-blue-700"
                  >
                    View all
                  </button>
                </div>

                {/* Stacked Mix Bar */}
                <div className="h-2 rounded-full bg-slate-100 overflow-hidden flex mb-4">
                  <div
                    className="bg-rose-500 transition-all"
                    style={{ width: `${(severityCounts.Critical / totalOpen) * 100}%` }}
                  />
                  <div
                    className="bg-amber-400 transition-all"
                    style={{ width: `${(severityCounts.High / totalOpen) * 100}%` }}
                  />
                  <div
                    className="bg-yellow-400 transition-all"
                    style={{ width: `${(severityCounts.Medium / totalOpen) * 100}%` }}
                  />
                  <div
                    className="bg-blue-400 transition-all"
                    style={{ width: `${(severityCounts.Low / totalOpen) * 100}%` }}
                  />
                </div>

                <div className="space-y-2.5">
                  {[
                    { label: 'Critical', count: severityCounts.Critical, color: 'text-rose-600', bg: 'bg-rose-50', icon: ShieldAlert },
                    { label: 'High', count: severityCounts.High, color: 'text-amber-600', bg: 'bg-amber-50', icon: AlertTriangle },
                    { label: 'Medium', count: severityCounts.Medium, color: 'text-yellow-600', bg: 'bg-yellow-50', icon: AlertTriangle },
                    { label: 'Low', count: severityCounts.Low, color: 'text-blue-600', bg: 'bg-blue-50', icon: Bell },
                  ].map((row) => {
                    const Icon = row.icon;
                    return (
                      <div key={row.label} className="flex items-center justify-between py-0.5">
                        <div className="flex items-center gap-2.5">
                          <span className={`w-6 h-6 rounded-lg ${row.bg} ${row.color} flex items-center justify-center`}>
                            <Icon className="w-3.5 h-3.5" />
                          </span>
                          <span className="text-xs font-medium text-slate-700">{row.label}</span>
                        </div>
                        <span className={`text-sm font-bold tabular-nums ${row.color}`}>{row.count}</span>
                      </div>
                    );
                  })}
                </div>
              </div>

              <div className="mt-4 pt-3 border-t border-slate-100 flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-500">Total Active</span>
                <span className="text-base font-extrabold text-slate-900 tabular-nums">{openAlerts.length}</span>
              </div>
            </div>

            {/* Recent Alerts */}
            <div className="md:col-span-4 rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">Recent Alerts</h2>
                  <span className="text-[11px] font-medium text-slate-400">Prioritized</span>
                </div>

                <div className="space-y-2.5">
                  {filteredAlerts.slice(0, 3).map((a) => (
                    <button
                      key={a.alert_id}
                      onClick={() => onNavigate('risks')}
                      className="w-full text-left rounded-xl border border-slate-200/80 bg-slate-50/60 hover:bg-blue-50/50 hover:border-blue-200 p-2.5 transition-all"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className={`px-2 py-0.5 text-[10px] font-bold rounded-md border ${sevBadge(a.severity)}`}>
                          {a.severity}
                        </span>
                        <span className="text-[11px] font-bold text-slate-700 tabular-nums">{a.risk_score}/100</span>
                      </div>
                      <p className="mt-1.5 text-xs font-bold text-slate-900 truncate">{a.title}</p>
                      <p className="text-[11px] text-slate-500 truncate">
                        {a.machine_id || a.category} · {a.production_line}
                      </p>
                    </button>
                  ))}
                  {filteredAlerts.length === 0 && (
                    <p className="text-xs text-slate-500 py-6 text-center">No matching active alerts.</p>
                  )}
                </div>
              </div>

              <button
                onClick={() => onNavigate('risks')}
                className="mt-3 text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
              >
                View all alerts <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {/* Bottom Row */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-4">
            {/* Predictive Analytics (Clean Non-Wrapping Y-Axis) */}
            <div className="md:col-span-6 rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm flex flex-col justify-between">
              <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                      Predictive Analytics
                    </h2>
                    <span className="px-1.5 py-0.5 rounded bg-slate-100 text-[10px] font-semibold text-slate-600">
                      mm/s
                    </span>
                  </div>
                  <div className="flex items-center gap-3 mt-1 text-[11px] text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <span className="w-3 h-0.5 bg-blue-600 inline-block" /> Actual
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="w-3 h-0.5 border-t-2 border-dashed border-violet-600 inline-block" /> Predicted
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <span className="w-2.5 h-2.5 rounded-sm bg-violet-200 inline-block" /> Confidence
                    </span>
                  </div>
                </div>
                <select
                  value={selectedAssetId}
                  onChange={(e) => setSelectedAssetId(e.target.value)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-semibold text-slate-700 focus:outline-none focus:border-blue-400"
                >
                  {machines.map((m) => (
                    <option key={m.machine_id} value={m.machine_id}>
                      {m.machine_id} · {m.machine_name}
                    </option>
                  ))}
                </select>
              </div>

              <div className="h-48">
                <ResponsiveContainer width="100%" height="100%">
                  <ComposedChart data={forecastData} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="time" stroke="#64748b" fontSize={10} />
                    <YAxis stroke="#64748b" fontSize={10} domain={[0, 12]} width={32} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#ffffff',
                        borderColor: '#cbd5e1',
                        borderRadius: 10,
                        fontSize: 12,
                      }}
                    />
                    {nowLabel && (
                      <ReferenceLine
                        x={nowLabel}
                        stroke="#94a3b8"
                        strokeDasharray="3 3"
                        label={{ value: 'Now', position: 'top', fill: '#475569', fontSize: 10 }}
                      />
                    )}
                    <Area
                      type="monotone"
                      dataKey="ciBand"
                      fill="#ddd6fe"
                      stroke="none"
                      fillOpacity={0.55}
                      name="Confidence Interval"
                    />
                    <Line
                      type="monotone"
                      dataKey="actual"
                      stroke="#2563eb"
                      strokeWidth={2.5}
                      dot={false}
                      name="Actual Vibration (mm/s)"
                    />
                    <Line
                      type="monotone"
                      dataKey="predicted"
                      stroke="#7c3aed"
                      strokeWidth={2.5}
                      strokeDasharray="5 4"
                      dot={false}
                      name="Predicted Vibration (mm/s)"
                    />
                  </ComposedChart>
                </ResponsiveContainer>
              </div>

              <div className="mt-3 rounded-xl bg-rose-50/90 border border-rose-200 px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2 text-rose-700 font-semibold">
                  <AlertTriangle className="w-4 h-4 shrink-0" />
                  <span>
                    {topPred && topPred.risk_score >= 55
                      ? `Failure window: Next 4–8h (${selectedMachine?.machine_id})`
                      : `${selectedMachine?.machine_id} operating normally`}
                  </span>
                </div>
                <div className="flex items-center gap-3">
                  <span className="font-bold text-slate-700 tabular-nums">
                    {Math.round((topPred?.disruption_probability ?? 0.15) * 100)}% risk
                  </span>
                  <button
                    onClick={() => onNavigate('intelligence')}
                    className="font-semibold text-blue-600 hover:text-blue-700"
                  >
                    View Analysis →
                  </button>
                </div>
              </div>
            </div>

            {/* Workflow Automation (Spacious Connected Pipeline, Zero Clipping) */}
            <div className="md:col-span-6 rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm flex flex-col justify-between">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">
                  Workflow Automation
                </h2>
                <button
                  onClick={() => onNavigate('whatif')}
                  className="text-xs font-semibold text-blue-600 hover:text-blue-700 inline-flex items-center gap-1"
                >
                  Open Ripple Sim <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>

              <div className="rounded-xl bg-gradient-to-br from-slate-50 to-blue-50/40 border border-slate-200/80 p-3.5 flex-1 flex flex-col justify-between gap-3">
                <div className="grid grid-cols-1 sm:grid-cols-3 gap-2.5 items-stretch">
                  {/* Step 1 */}
                  <div className="rounded-xl bg-white border border-rose-200 p-3 shadow-sm flex flex-col justify-between">
                    <div>
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-rose-600">
                        <ShieldAlert className="w-3.5 h-3.5 shrink-0" /> 1. Trigger
                      </div>
                      <p className="mt-1.5 text-xs font-bold text-slate-800 line-clamp-2">
                        {topMachineAlert?.title || 'Vibration & Temp Spike'}
                      </p>
                    </div>
                    <p className="mt-2 text-[10px] font-semibold text-slate-500">
                      {topMachineAlert?.machine_id || 'M-101'} · Risk {topMachineAlert?.risk_score ?? 89}
                    </p>
                  </div>

                  {/* Step 2 */}
                  <div className="rounded-xl bg-white border border-indigo-200 p-3 shadow-sm flex flex-col justify-between">
                    <div>
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-indigo-600">
                        <Cpu className="w-3.5 h-3.5 shrink-0" /> 2. AI Engine
                      </div>
                      <p className="mt-1.5 text-xs font-bold text-slate-800">IsolationForest + RF</p>
                    </div>
                    <p className="mt-2 text-[10px] font-semibold text-slate-500">
                      NLP + Impact Scored
                    </p>
                  </div>

                  {/* Step 3 */}
                  <div className="flex flex-col gap-2">
                    <div className="flex-1 rounded-xl bg-white border border-blue-200 p-2.5 shadow-sm">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-blue-600">
                        <Wrench className="w-3.5 h-3.5 shrink-0" /> 3a. Dispatch
                      </div>
                      <p className="mt-0.5 text-[10px] text-slate-600">Maintenance & Reroute</p>
                    </div>
                    <div className="flex-1 rounded-xl bg-white border border-emerald-200 p-2.5 shadow-sm">
                      <div className="flex items-center gap-1.5 text-[11px] font-bold text-emerald-600">
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0" /> 3b. Escalate
                      </div>
                      <p className="mt-0.5 text-[10px] text-slate-600">Audit Log Recorded</p>
                    </div>
                  </div>
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500 pt-2 border-t border-slate-200/70">
                  <span className="inline-flex items-center gap-1.5">
                    <GitBranch className="w-3.5 h-3.5 text-indigo-500" />
                    Active Role: <strong className="text-slate-800">{role}</strong>
                  </span>
                  <button
                    onClick={() => onNavigate('risks')}
                    className="font-semibold text-blue-600 hover:text-blue-700"
                  >
                    Approve / Escalate Actions →
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>

        {/* Right Column (3 Columns): AI Insights + System Activity */}
        <div className="xl:col-span-3 space-y-4">
          <div className="rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">AI Insights</h2>
              <button
                onClick={() => onNavigate('assistant')}
                className="text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                View all
              </button>
            </div>

            <div className="space-y-3">
              <div className="rounded-xl bg-indigo-50/70 border border-indigo-100 p-3">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-indigo-700">
                    <Sparkles className="w-3.5 h-3.5" /> Anomaly Detected
                  </span>
                  <span className="text-[10px] font-semibold text-indigo-500">Live</span>
                </div>
                <p className="mt-1.5 text-[11px] text-slate-600 leading-relaxed line-clamp-4">
                  {topMachineAlert?.ai_explanation ||
                    'ML model detected elevated vibration and thermal drift on Hydraulic Press M-101.'}
                </p>
                <button
                  onClick={() => onNavigate('intelligence')}
                  className="mt-2 px-2.5 py-1 rounded-lg bg-white border border-indigo-200 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50 shadow-sm"
                >
                  View Insight
                </button>
              </div>

              <div className="rounded-xl bg-emerald-50/70 border border-emerald-100 p-3">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-emerald-700">
                    <TrendingUp className="w-3.5 h-3.5" /> Cost-of-Inaction Simulator
                  </span>
                  <span className="text-[10px] font-semibold text-emerald-600">What-If</span>
                </div>
                <p className="mt-1.5 text-[11px] text-slate-600 leading-relaxed">
                  {standbyMachine
                    ? `Standby ${standbyMachine.machine_id} (${standbyMachine.machine_name}) is ready. Rerouting load protects SLA delivery.`
                    : 'Run What-If Ripple Simulation to balance cross-line capacity.'}
                </p>
                <button
                  onClick={() => onNavigate('whatif')}
                  className="mt-2 px-2.5 py-1 rounded-lg bg-white border border-emerald-200 text-[11px] font-semibold text-emerald-700 hover:bg-emerald-50 shadow-sm"
                >
                  Simulate Savings
                </button>
              </div>

              <div className="rounded-xl bg-sky-50/70 border border-sky-100 p-3">
                <div className="flex items-center justify-between">
                  <span className="inline-flex items-center gap-1.5 text-xs font-bold text-sky-700">
                    <Layers className="w-3.5 h-3.5" /> Cross-Input Risk
                  </span>
                  <span className="text-[10px] font-semibold text-sky-600">Supply & Shift</span>
                </div>
                <p className="mt-1.5 text-[11px] text-slate-600 leading-relaxed">
                  {nonMachineAlert
                    ? `${nonMachineAlert.title}: ${nonMachineAlert.root_cause}`
                    : 'Material inventory, quality, and shift staffing are nominal for this plant.'}
                </p>
                <button
                  onClick={() => onNavigate('assistant')}
                  className="mt-2 px-2.5 py-1 rounded-lg bg-white border border-sky-200 text-[11px] font-semibold text-sky-700 hover:bg-sky-50 shadow-sm"
                >
                  Ask Copilot
                </button>
              </div>
            </div>
          </div>

          <div className="rounded-2xl bg-sky-50/80 backdrop-blur-md border border-cyan-200/70 p-4 shadow-sm">
            <div className="flex items-center justify-between mb-3">
              <h2 className="text-xs font-bold uppercase tracking-wider text-slate-700">System Activity</h2>
              <button
                onClick={() => onNavigate('risks')}
                className="text-xs font-semibold text-blue-600 hover:text-blue-700"
              >
                View all
              </button>
            </div>
            <div className="space-y-2.5">
              {auditLogs.slice(0, 4).map((log) => (
                <div key={log.log_id} className="flex items-start gap-2.5 text-xs">
                  <div className="w-6 h-6 rounded-lg bg-blue-50 border border-blue-100 text-blue-600 flex items-center justify-center shrink-0 mt-0.5">
                    <Database className="w-3.5 h-3.5" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="font-semibold text-slate-800 truncate">{log.action_type}</p>
                    <p className="text-[11px] text-slate-500 truncate">{log.details}</p>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
