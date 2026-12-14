import React, { useState, useEffect } from 'react';
import {
  AlertCircle,
  Cpu,
  Flame,
  Gauge,
  Package,
  ShieldCheck,
  Users,
  Wrench,
} from 'lucide-react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
  Legend,
} from 'recharts';

function riskBadge(score) {
  if (score >= 75) return 'bg-rose-50 text-rose-700 border-rose-200';
  if (score >= 55) return 'bg-amber-50 text-amber-700 border-amber-200';
  if (score >= 30) return 'bg-yellow-50 text-yellow-700 border-yellow-200';
  return 'bg-emerald-50 text-emerald-700 border-emerald-200';
}

export default function DisruptionIntelligenceScreen({ machines, operations, modelHealth, role, onRetrain }) {
  const [selectedId, setSelectedId] = useState('M-101');
  const [retraining, setRetraining] = useState(false);

  useEffect(() => {
    if (machines.length && !machines.some((m) => m.machine_id === selectedId)) {
      setSelectedId(machines[0].machine_id);
    }
  }, [machines, selectedId]);

  const selected = machines.find((m) => m.machine_id === selectedId) || machines[0];
  if (!selected) return null;

  const pred = selected.prediction || {};
  const latest = selected.latest_reading || {};
  const thresh = selected.thresholds || {};
  const oee = selected.oee || {};
  const compPred = selected.component_prediction || {};
  const compProbs = Object.entries(compPred.component_probabilities || {}).sort((a, b) => b[1] - a[1]);

  return (
    <div className="space-y-5">
      {/* Machine Risk Cards Selector */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3.5">
        {machines.map((m) => {
          const score = m.prediction?.risk_score ?? 0;
          const isSelected = m.machine_id === selected.machine_id;
          return (
            <button
              key={m.machine_id}
              onClick={() => setSelectedId(m.machine_id)}
              className={`text-left rounded-xl border p-3.5 shadow-sm transition-all ${
                isSelected
                  ? 'border-blue-500 bg-blue-50/50 ring-2 ring-blue-500/20'
                  : 'border-slate-200 bg-white hover:border-slate-300'
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-slate-900 flex items-center gap-1.5">
                  <Cpu className="w-3.5 h-3.5 text-blue-600" />
                  {m.machine_id}
                </span>
                <span className={`px-2 py-0.5 text-[11px] font-bold rounded-full border ${riskBadge(score)}`}>
                  {score}/100
                </span>
              </div>
              <p className="mt-1.5 text-xs font-semibold text-slate-700 truncate">{m.machine_name}</p>
              <div className="mt-2 flex items-center justify-between text-[11px] text-slate-500">
                <span>{m.latest_reading?.temperature?.toFixed(1)}°C</span>
                <span>{m.latest_reading?.vibration?.toFixed(1)} mm/s</span>
                <span>{m.latest_reading?.throughput_rate?.toFixed(0)}% spd</span>
              </div>
            </button>
          );
        })}
      </div>

      {/* Selected Machine Deep Dive */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Time-series Telemetry Chart */}
        <div className="lg:col-span-8 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-base font-bold text-slate-900">
                  {selected.machine_id} · {selected.machine_name} Telemetry Trend
                </h2>
                {pred.is_anomaly && (
                  <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 border border-rose-200 px-2.5 py-0.5 text-[11px] font-semibold text-rose-700">
                    <AlertCircle className="w-3 h-3" /> ML Anomaly Detected
                  </span>
                )}
              </div>
              <p className="text-xs text-slate-500 mt-0.5">
                {selected.production_line} · Normal Temp: {thresh.temp_min}–{thresh.temp_max}°C · Vibration Limit:{' '}
                {thresh.vibration_max} mm/s
              </p>
            </div>
            <div className="flex items-center gap-4 text-xs">
              <div className="flex items-center gap-1.5 text-rose-600 font-bold">
                <Flame className="w-4 h-4" />
                {latest.temperature?.toFixed(1)}°C
              </div>
              <div className="flex items-center gap-1.5 text-amber-600 font-bold">
                <Gauge className="w-4 h-4" />
                {latest.vibration?.toFixed(1)} mm/s
              </div>
            </div>
          </div>

          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={selected.history}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="time" stroke="#64748b" fontSize={11} />
                <YAxis yAxisId="left" stroke="#e11d48" fontSize={11} domain={[40, 105]} />
                <YAxis yAxisId="right" orientation="right" stroke="#d97706" fontSize={11} domain={[0, 12]} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#ffffff', borderColor: '#cbd5e1', borderRadius: 8 }}
                />
                <Legend />
                <ReferenceLine
                  yAxisId="left"
                  y={thresh.temp_max}
                  stroke="#e11d48"
                  strokeDasharray="4 4"
                  label={{ value: 'Max Temp', fill: '#be123c', fontSize: 10 }}
                />
                <ReferenceLine
                  yAxisId="right"
                  y={thresh.vibration_max}
                  stroke="#d97706"
                  strokeDasharray="4 4"
                  label={{ value: 'Max Vib', fill: '#b45309', fontSize: 10 }}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="temperature"
                  name="Temperature (°C)"
                  stroke="#e11d48"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  yAxisId="right"
                  type="monotone"
                  dataKey="vibration"
                  name="Vibration (mm/s)"
                  stroke="#d97706"
                  strokeWidth={2.5}
                  dot={false}
                />
                <Line
                  yAxisId="left"
                  type="monotone"
                  dataKey="throughput_rate"
                  name="Speed (%)"
                  stroke="#2563eb"
                  strokeWidth={2}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Explainability & Feature Contributions */}
        <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-5 shadow-sm flex flex-col justify-between gap-4">
          <div>
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-sm font-bold text-slate-900">AI Explainability & Risk Drivers</h2>
              <span className={`px-2.5 py-0.5 text-xs font-bold rounded-full border ${riskBadge(pred.risk_score || 0)}`}>
                {pred.severity} ({pred.risk_score}/100)
              </span>
            </div>
            <p className="mt-2.5 text-xs text-slate-700 leading-relaxed bg-slate-50 rounded-lg p-3 border border-slate-200">
              {pred.prediction_reason}
            </p>

            <div className="mt-4 space-y-3">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500">
                Signal Contribution Breakdown
              </p>
              {(pred.feature_contributions || []).map((c) => (
                <div key={c.factor}>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="text-slate-800 font-medium">{c.factor}</span>
                    <span className="text-blue-600 font-bold">{c.contribution_pct}%</span>
                  </div>
                  <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-blue-600 to-indigo-500 rounded-full"
                      style={{ width: `${Math.min(100, c.contribution_pct)}%` }}
                    />
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">{c.observed}</p>
                </div>
              ))}
            </div>
          </div>

          {selected.maintenance && (
            <div className="pt-3 border-t border-slate-100 text-xs space-y-1">
              <div className="flex items-center gap-1.5 font-semibold text-slate-800">
                <Wrench className="w-3.5 h-3.5 text-amber-600" />
                Maintenance: {selected.maintenance.maintenance_status} ({selected.maintenance.days_since_maintenance}d ago)
              </div>
              <p className="text-slate-500">{selected.maintenance.issue_notes}</p>
            </div>
          )}
        </div>
      </div>

      {/* OEE Pillars + XGBoost Multi-Class Component Failure + Model Health */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm">
          <h3 className="text-sm font-bold text-slate-900 mb-3">
            {selected.machine_id} OEE Pillars (A × P × Q)
          </h3>
          <div className="grid grid-cols-4 gap-2 text-center">
            {[
              { label: 'Availability', val: oee.availability ?? 98, color: 'text-blue-600 bg-blue-50 border-blue-100' },
              { label: 'Performance', val: oee.performance ?? 90, color: 'text-indigo-600 bg-indigo-50 border-indigo-100' },
              { label: 'Quality', val: oee.quality ?? 96, color: 'text-emerald-600 bg-emerald-50 border-emerald-100' },
              { label: 'OEE Total', val: oee.oee ?? 85, color: 'text-slate-900 bg-slate-100 border-slate-200' },
            ].map((p) => (
              <div key={p.label} className={`rounded-lg border p-2.5 ${p.color}`}>
                <p className="text-[10px] font-bold uppercase">{p.label}</p>
                <p className="text-base font-extrabold mt-1 tabular-nums">{p.val}%</p>
              </div>
            ))}
          </div>
          {compPred.rolling_features && (
            <p className="mt-3 text-[11px] text-slate-500">
              Rolling slopes: Temp <strong className="text-slate-700">{compPred.rolling_features.temp_slope_per_hr}°C/h</strong> · Vib{' '}
              <strong className="text-slate-700">{compPred.rolling_features.vib_slope_per_hr} mm/s/h</strong> · Std{' '}
              <strong className="text-slate-700">{compPred.rolling_features.vib_volatility_std}</strong>
            </p>
          )}
        </div>

        <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-bold text-slate-900">XGBoost Component Failure Classifier</h3>
            <span className="px-2 py-0.5 rounded-full bg-indigo-50 border border-indigo-200 text-[10px] font-bold text-indigo-700 uppercase">
              Target: {compPred.predicted_component || 'none'}
            </span>
          </div>
          <div className="space-y-2">
            {compProbs.map(([cls, prob]) => (
              <div key={cls} className="text-xs">
                <div className="flex justify-between mb-0.5">
                  <span className="font-medium text-slate-700 capitalize">{cls.replace('_', ' ')}</span>
                  <span className="font-bold text-slate-900 tabular-nums">{Math.round(prob * 100)}%</span>
                </div>
                <div className="h-1.5 rounded-full bg-slate-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      cls === 'none' ? 'bg-emerald-500' : prob >= 0.25 ? 'bg-rose-500' : 'bg-blue-500'
                    }`}
                    style={{ width: `${Math.min(100, Math.round(prob * 100))}%` }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="lg:col-span-4 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-sm font-bold text-slate-900">ML Model Evaluation & Drift</h3>
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-[10px] font-bold text-emerald-700">
                {modelHealth?.model_version || 'v2.active'}
              </span>
            </div>
            <p className="text-[11px] text-slate-500 mb-2">
              {modelHealth?.architecture || 'XGBoost 5-Class + IsolationForest + RandomForest'}
            </p>
            {modelHealth?.rf_evaluation && (
              <div className="grid grid-cols-4 gap-1.5 text-center mb-2.5">
                <div className="rounded bg-blue-50 border border-blue-100 p-1.5">
                  <p className="text-[9px] font-bold text-blue-600 uppercase">RF F1</p>
                  <p className="text-xs font-extrabold text-slate-900 tabular-nums">{modelHealth.rf_evaluation.f1_score}</p>
                </div>
                <div className="rounded bg-indigo-50 border border-indigo-100 p-1.5">
                  <p className="text-[9px] font-bold text-indigo-600 uppercase">ROC-AUC</p>
                  <p className="text-xs font-extrabold text-slate-900 tabular-nums">{modelHealth.rf_evaluation.roc_auc}</p>
                </div>
                <div className="rounded bg-purple-50 border border-purple-100 p-1.5">
                  <p className="text-[9px] font-bold text-purple-600 uppercase">XGB F1</p>
                  <p className="text-xs font-extrabold text-slate-900 tabular-nums">{modelHealth?.xgb_evaluation?.f1_macro}</p>
                </div>
                <div className="rounded bg-emerald-50 border border-emerald-100 p-1.5">
                  <p className="text-[9px] font-bold text-emerald-600 uppercase">Test N</p>
                  <p className="text-xs font-extrabold text-slate-900 tabular-nums">{modelHealth?.test_samples || 240}</p>
                </div>
              </div>
            )}
            <div className="grid grid-cols-2 gap-2 text-xs">
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <span className="text-[10px] font-semibold text-slate-500 uppercase">Drift Status</span>
                <p className="font-bold text-slate-900 mt-0.5">{modelHealth?.drift_status || 'Nominal'}</p>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200 p-2">
                <span className="text-[10px] font-semibold text-slate-500 uppercase">Saved Bundle</span>
                <p className="font-bold text-slate-900 mt-0.5 truncate">{modelHealth?.dataset_source || 'historical_training.csv'}</p>
              </div>
            </div>
            {modelHealth?.rf_evaluation?.confusion_matrix && (
              <p className="mt-2 text-[10px] text-slate-500 font-mono">
                RF Confusion Matrix (20% holdout): {JSON.stringify(modelHealth.rf_evaluation.confusion_matrix)}
              </p>
            )}
            <p className="mt-1.5 text-[10px] text-amber-700 bg-amber-50 border border-amber-200 rounded px-2 py-1">
              {modelHealth?.evaluation_disclaimer || 'Synthetic demonstration split metrics; not validated industrial accuracy.'}
            </p>
          </div>
          {role === 'Plant Manager' && onRetrain && (
            <button
              disabled={retraining}
              onClick={async () => {
                setRetraining(true);
                try {
                  await onRetrain();
                } finally {
                  setRetraining(false);
                }
              }}
              className="mt-2.5 w-full py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-xs font-semibold text-white"
            >
              {retraining ? 'Retraining & Saving Artifacts...' : 'Retrain & Evaluate Saved Models'}
            </button>
          )}
        </div>
      </div>

      {/* Multi-Source Plant Constraints (Material, Quality, Workforce) */}
      {operations && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* Material Inventory */}
          <div className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <Package className="w-4 h-4 text-amber-600" />
              <h3 className="text-sm font-bold text-slate-900">Material Availability</h3>
            </div>
            <div className="space-y-2.5">
              {operations.inventory.map((item) => (
                <div key={item.material_id} className="rounded-lg bg-slate-50 border border-slate-200/80 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">{item.material_name}</span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        item.supplier_status === 'Delayed'
                          ? 'bg-rose-100 text-rose-700'
                          : item.supplier_status === 'At Risk'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}
                    >
                      {item.supplier_status}
                    </span>
                  </div>
                  <p className="text-slate-500 mt-1">
                    Stock: {item.available_quantity} / {item.required_quantity} · ETA {item.eta_hours}h
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Quality Inspections */}
          <div className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <ShieldCheck className="w-4 h-4 text-blue-600" />
              <h3 className="text-sm font-bold text-slate-900">Quality Inspections</h3>
            </div>
            <div className="space-y-2.5">
              {operations.quality.map((q) => (
                <div key={q.batch_id} className="rounded-lg bg-slate-50 border border-slate-200/80 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">
                      {q.batch_id} ({q.machine_id})
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        q.defect_rate_pct >= 5
                          ? 'bg-rose-100 text-rose-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}
                    >
                      {q.defect_rate_pct}% defect
                    </span>
                  </div>
                  <p className="text-slate-500 mt-1">
                    {q.defective_quantity}/{q.inspected_quantity} defective · {q.defect_type}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {/* Shift Workforce */}
          <div className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-4 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <Users className="w-4 h-4 text-indigo-600" />
              <h3 className="text-sm font-bold text-slate-900">Workforce & Shift Schedules</h3>
            </div>
            <div className="space-y-2.5">
              {operations.shifts.map((s) => (
                <div key={s.shift_id} className="rounded-lg bg-slate-50 border border-slate-200/80 p-3 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900">
                      {s.shift_id} · {s.shift_time}
                    </span>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${
                        s.workers_available < s.workers_required - 1
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-emerald-100 text-emerald-700'
                      }`}
                    >
                      {s.workers_available}/{s.workers_required} staff
                    </span>
                  </div>
                  <p className="text-slate-500 mt-1">{s.critical_skill_gap}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
