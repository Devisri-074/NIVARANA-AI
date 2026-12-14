import React, { useCallback, useEffect, useState } from 'react';
import {
  ArrowRight,
  Check,
  ClipboardCopy,
  DollarSign,
  FileText,
  GitBranch,
  MessageSquareText,
  Sliders,
  Sparkles,
  TrendingDown,
  TrendingUp,
} from 'lucide-react';
import { api } from '../api';

export default function WhatIfSimulatorScreen({ role, plantId = 'PLANT-NORTH' }) {
  const [reroutePct, setReroutePct] = useState(75);
  const [workers, setWorkers] = useState(3);
  const [expediteMaterial, setExpediteMaterial] = useState(true);
  const [delayHours, setDelayHours] = useState(0);

  const [simData, setSimData] = useState(null);
  const [nlpSignals, setNlpSignals] = useState([]);
  const [brief, setBrief] = useState(null);
  const [copied, setCopied] = useState(false);

  const runSim = useCallback(async () => {
    const res = await api.simulateWhatIf({
      plant_id: plantId,
      reroute_to_m102_pct: reroutePct,
      cross_assign_workers: workers,
      expedite_material: expediteMaterial,
      delay_maintenance_hours: delayHours,
    });
    setSimData(res);
  }, [plantId, reroutePct, workers, expediteMaterial, delayHours]);

  useEffect(() => {
    runSim();
  }, [runSim]);

  useEffect(() => {
    api.getNlpInsights(plantId).then(setNlpSignals).catch(() => {});
    api.getHandoverBrief(plantId).then(setBrief).catch(() => {});
  }, [role, plantId]);

  const handleCopyBrief = () => {
    if (!brief?.summary_text) return;
    navigator.clipboard.writeText(brief.summary_text);
    setCopied(true);
    setTimeout(() => setCopied(false), 2500);
  };

  const base = simData?.baseline_do_nothing;
  const out = simData?.simulated_outcome;

  return (
    <div className="space-y-5">
      {/* Header Banner */}
      <div className="rounded-xl bg-gradient-to-r from-blue-50 via-indigo-50 to-sky-50 border border-blue-200/80 p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <span className="px-2 py-0.5 rounded-full bg-blue-600 text-white text-[10px] font-bold uppercase tracking-wider">
              Differentiator
            </span>
            <h2 className="text-sm font-bold text-slate-900">
              Cascading Blast-Radius Simulator & Financial Cost-of-Inaction Engine
            </h2>
          </div>
          <p className="text-xs text-slate-600 mt-1">
            Unlike isolated machine alerts, Nivarana AI models upstream-to-downstream line starvation, SLA penalties, and unstructured technician note NLP.
          </p>
        </div>
        <button
          onClick={() => {
            setReroutePct(75);
            setWorkers(3);
            setExpediteMaterial(true);
            setDelayHours(0);
          }}
          className="px-3 py-1.5 rounded-lg bg-white/75 backdrop-blur-md border border-blue-200 text-xs font-semibold text-blue-700 hover:bg-blue-50 shadow-sm"
        >
          Apply AI Recommended Plan
        </button>
      </div>

      {/* Interactive Levers + Financial Comparison */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Interactive Sliders */}
        <div className="lg:col-span-5 rounded-xl bg-white/75 backdrop-blur-md border border-slate-200 p-5 shadow-sm space-y-4">
          <div className="flex items-center gap-2">
            <Sliders className="w-4 h-4 text-blue-600" />
            <h3 className="text-sm font-bold text-slate-900">Decision What-If Controls</h3>
          </div>

          <div className="space-y-4 text-xs">
            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>Reroute M-101 Load to Standby M-102</span>
                <span className="text-blue-600">{reroutePct}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                value={reroutePct}
                onChange={(e) => setReroutePct(Number(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>

            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>Cross-Assign Float Operators to Line B</span>
                <span className="text-blue-600">+{workers} operators</span>
              </div>
              <input
                type="range"
                min="0"
                max="5"
                step="1"
                value={workers}
                onChange={(e) => setWorkers(Number(e.target.value))}
                className="w-full accent-blue-600"
              />
            </div>

            <div>
              <div className="flex justify-between font-semibold text-slate-700 mb-1">
                <span>Delay M-101 Maintenance Inspection</span>
                <span className={delayHours > 0 ? 'text-rose-600' : 'text-emerald-600'}>
                  +{delayHours} hours
                </span>
              </div>
              <input
                type="range"
                min="0"
                max="12"
                step="1"
                value={delayHours}
                onChange={(e) => setDelayHours(Number(e.target.value))}
                className="w-full accent-rose-500"
              />
            </div>

            <label className="flex items-center justify-between rounded-lg bg-slate-50 border border-slate-200 px-3 py-2.5 cursor-pointer">
              <span className="font-semibold text-slate-700">Expedite Backup Steel Coil (RM-101)</span>
              <input
                type="checkbox"
                checked={expediteMaterial}
                onChange={(e) => setExpediteMaterial(e.target.checked)}
                className="w-4 h-4 accent-blue-600"
              />
            </label>
          </div>
        </div>

        {/* Do Nothing vs Simulated Outcome */}
        <div className="lg:col-span-7 space-y-4">
          {base && out && (
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
              <div className="rounded-xl bg-white/75 backdrop-blur-md border border-rose-200 p-4 shadow-sm">
                <p className="text-[11px] font-bold uppercase text-rose-600 flex items-center gap-1">
                  <TrendingDown className="w-3.5 h-3.5" /> If No Action Taken
                </p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  ${base.financial_exposure_usd.toLocaleString()}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {base.units_at_risk} units lost · {base.on_time_delivery_pct}% SLA odds
                </p>
              </div>

              <div className="rounded-xl bg-white/75 backdrop-blur-md border border-blue-200 p-4 shadow-sm">
                <p className="text-[11px] font-bold uppercase text-blue-600 flex items-center gap-1">
                  <TrendingUp className="w-3.5 h-3.5" /> Simulated Outcome
                </p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  ${out.financial_exposure_usd.toLocaleString()}
                </p>
                <p className="text-xs text-slate-500 mt-1">
                  {out.units_at_risk} units at risk · {out.on_time_delivery_pct}% SLA odds
                </p>
              </div>

              <div
                className={`rounded-xl border p-4 shadow-sm ${
                  out.net_savings_usd >= 0
                    ? 'bg-emerald-50/70 border-emerald-200'
                    : 'bg-rose-50/70 border-rose-200'
                }`}
              >
                <p
                  className={`text-[11px] font-bold uppercase flex items-center gap-1 ${
                    out.net_savings_usd >= 0 ? 'text-emerald-700' : 'text-rose-700'
                  }`}
                >
                  <DollarSign className="w-3.5 h-3.5" /> Net Value Protected
                </p>
                <p className="mt-2 text-2xl font-bold text-slate-900">
                  {out.net_savings_usd >= 0 ? '+' : ''}${out.net_savings_usd.toLocaleString()}
                </p>
                <p className="text-xs text-slate-600 mt-1">
                  {out.recovered_units} units saved · {out.projected_completion_pct}% target met
                </p>
              </div>
            </div>
          )}

          {/* Cross-Line Ripple Dependency Graph */}
          <div className="rounded-xl bg-white/75 backdrop-blur-md border border-slate-200 p-5 shadow-sm">
            <div className="flex items-center gap-2 mb-3">
              <GitBranch className="w-4 h-4 text-indigo-600" />
              <h3 className="text-sm font-bold text-slate-900">
                Cross-Line Cascading Ripple Graph (Upstream → Downstream)
              </h3>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(simData?.cascade_graph || []).map((node, idx) => (
                <div key={node.stage} className="relative flex items-stretch gap-2">
                  <div
                    className={`flex-1 rounded-xl border p-3.5 ${
                      node.health_pct < 50
                        ? 'bg-rose-50/70 border-rose-200'
                        : node.health_pct < 78
                        ? 'bg-amber-50/70 border-amber-200'
                        : 'bg-emerald-50/70 border-emerald-200'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-[10px] font-bold uppercase text-slate-500">Stage {idx + 1}</span>
                      <span className="text-xs font-bold text-slate-900">{node.health_pct}% Health</span>
                    </div>
                    <p className="mt-1 text-xs font-bold text-slate-900">{node.line}</p>
                    <p className="text-[11px] text-slate-600 mt-0.5">{node.assets}</p>
                    <div className="mt-2 flex items-center justify-between text-[11px]">
                      <span className="font-semibold text-slate-700">{node.status}</span>
                      {node.ripple_to_next_pct > 0 && (
                        <span className="text-rose-600 font-medium">
                          -{node.ripple_to_next_pct}% ripple →
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Textual Maintenance Note NLP + Shift Handover Brief */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        {/* Unstructured Note NLP Extractor */}
        <div className="lg:col-span-7 rounded-xl bg-white/75 backdrop-blur-md border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-3">
            <MessageSquareText className="w-4 h-4 text-indigo-600" />
            <h3 className="text-sm font-bold text-slate-900">
              Unstructured Technician Note NLP & Causal Linkage
            </h3>
          </div>
          <div className="space-y-3">
            {nlpSignals.map((sig) => (
              <div key={sig.machine_id} className="rounded-lg bg-slate-50 border border-slate-200/80 p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-bold text-slate-900">
                    {sig.machine_id} · {sig.machine_name}
                  </span>
                  <div className="flex flex-wrap gap-1.5">
                    {sig.nlp_tags.map((t) => (
                      <span
                        key={t.keyword}
                        className="px-2 py-0.5 rounded-full bg-indigo-50 border border-indigo-200 text-[10px] font-bold text-indigo-700"
                      >
                        NLP: {t.tag}
                      </span>
                    ))}
                  </div>
                </div>
                <p className="text-xs italic text-slate-600">"{sig.raw_note}"</p>
                <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-700 pt-1">
                  {sig.causal_chain.map((step, i) => (
                    <React.Fragment key={i}>
                      <span className="px-2 py-0.5 rounded bg-white/75 backdrop-blur-md border border-slate-200 font-medium">
                        {step}
                      </span>
                      {i < sig.causal_chain.length - 1 && <ArrowRight className="w-3 h-3 text-slate-400" />}
                    </React.Fragment>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Auto-Generated Shift Handover Brief */}
        <div className="lg:col-span-5 rounded-xl bg-white/75 backdrop-blur-md border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <FileText className="w-4 h-4 text-blue-600" />
                <h3 className="text-sm font-bold text-slate-900">Auto-Generated Shift Handover Brief</h3>
              </div>
              <button
                onClick={handleCopyBrief}
                className="px-2.5 py-1 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700 inline-flex items-center gap-1"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <ClipboardCopy className="w-3.5 h-3.5" />}
                {copied ? 'Copied' : 'Copy Brief'}
              </button>
            </div>
            <pre className="rounded-lg bg-slate-50 border border-slate-200 p-3.5 text-[11px] text-slate-700 font-mono whitespace-pre-wrap leading-relaxed max-h-72 overflow-y-auto">
              {brief?.summary_text || 'Generating handover brief...'}
            </pre>
          </div>
          <p className="mt-3 text-[11px] text-slate-500 flex items-center gap-1.5">
            <Sparkles className="w-3.5 h-3.5 text-blue-500" />
            Ready for outgoing-to-incoming shift handoff & executive reporting.
          </p>
        </div>
      </div>
    </div>
  );
}

