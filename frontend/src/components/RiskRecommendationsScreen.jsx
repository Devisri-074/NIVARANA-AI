import React, { useState } from 'react';
import {
  AlertTriangle,
  ArrowUpRight,
  Check,
  CheckCircle2,
  Clock,
  FileText,
  ShieldAlert,
} from 'lucide-react';

function sevBadge(sev) {
  if (sev === 'Critical') return 'bg-rose-50 text-rose-700 border-rose-200';
  if (sev === 'High') return 'bg-amber-50 text-amber-700 border-amber-200';
  if (sev === 'Medium') return 'bg-yellow-50 text-yellow-700 border-yellow-200';
  return 'bg-emerald-50 text-emerald-700 border-emerald-200';
}

function statusBadge(status) {
  if (status === 'Resolved') return 'bg-emerald-50 text-emerald-700 border-emerald-200';
  if (status === 'Escalated') return 'bg-purple-50 text-purple-700 border-purple-200';
  if (status === 'Acknowledged') return 'bg-blue-50 text-blue-700 border-blue-200';
  return 'bg-rose-50 text-rose-700 border-rose-200';
}

export default function RiskRecommendationsScreen({ alertsData, role, onAlertAction, onRecDecision }) {
  const [filterSeverity, setFilterSeverity] = useState('All');
  const [resolutionDraft, setResolutionDraft] = useState({});
  const [busyId, setBusyId] = useState(null);

  const alerts = alertsData?.alerts || [];
  const auditLogs = alertsData?.audit_logs || [];

  const filtered =
    filterSeverity === 'All' ? alerts : alerts.filter((a) => a.severity === filterSeverity);

  const handleAction = async (alertId, action) => {
    setBusyId(alertId);
    try {
      await onAlertAction(alertId, {
        action,
        actor_role: role,
        notes: resolutionDraft[alertId] || undefined,
      });
    } finally {
      setBusyId(null);
    }
  };

  const handleRec = async (recId, decision) => {
    setBusyId(recId);
    try {
      await onRecDecision(recId, { decision, actor_role: role });
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-5">
      {/* Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <div className="flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 text-rose-600" />
          <span className="text-sm font-bold text-slate-900">
            Prioritized Disruption Alerts & Action Queue ({filtered.length})
          </span>
        </div>
        <div className="flex items-center gap-2">
          {['All', 'Critical', 'High', 'Medium'].map((sev) => (
            <button
              key={sev}
              onClick={() => setFilterSeverity(sev)}
              className={`px-3 py-1 rounded-lg text-xs font-semibold transition-colors ${
                filterSeverity === sev
                  ? 'bg-blue-600 text-white'
                  : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
              }`}
            >
              {sev}
            </button>
          ))}
        </div>
      </div>

      {/* Alert Cards */}
      <div className="space-y-4">
        {filtered.map((alert) => (
          <div
            key={alert.alert_id}
            className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-5 shadow-sm space-y-4"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`px-2.5 py-0.5 text-xs font-bold rounded-full border ${sevBadge(alert.severity)}`}>
                    {alert.severity} · {alert.risk_score}/100
                  </span>
                  <span className={`px-2.5 py-0.5 text-xs font-semibold rounded-full border ${statusBadge(alert.status)}`}>
                    {alert.status}
                  </span>
                  <span className="text-xs text-slate-500">
                    {alert.category} · {alert.production_line}
                  </span>
                </div>
                <h3 className="mt-2 text-base font-bold text-slate-900">{alert.title}</h3>
              </div>

              {/* Escalation / Acknowledgement Workflow Buttons */}
              <div className="flex flex-wrap items-center gap-2">
                {alert.status === 'Open' && (
                  <button
                    disabled={busyId === alert.alert_id}
                    onClick={() => handleAction(alert.alert_id, 'acknowledge')}
                    className="px-3 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-700 text-xs font-semibold text-white transition-colors"
                  >
                    Acknowledge
                  </button>
                )}
                {alert.status !== 'Resolved' && alert.status !== 'Escalated' && (
                  <button
                    disabled={busyId === alert.alert_id}
                    onClick={() => handleAction(alert.alert_id, 'escalate')}
                    className="px-3 py-1.5 rounded-lg bg-indigo-600 hover:bg-indigo-700 text-xs font-semibold text-white inline-flex items-center gap-1 transition-colors"
                  >
                    Escalate <ArrowUpRight className="w-3.5 h-3.5" />
                  </button>
                )}
                {alert.status !== 'Resolved' ? (
                  <button
                    disabled={busyId === alert.alert_id}
                    onClick={() => handleAction(alert.alert_id, 'resolve')}
                    className="px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-xs font-semibold text-white inline-flex items-center gap-1 transition-colors"
                  >
                    <CheckCircle2 className="w-3.5 h-3.5" /> Mark Resolved
                  </button>
                ) : (
                  <button
                    disabled={busyId === alert.alert_id}
                    onClick={() => handleAction(alert.alert_id, 'reopen')}
                    className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-xs font-semibold text-slate-700"
                  >
                    Reopen
                  </button>
                )}
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
              <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
                <p className="font-bold text-slate-500 uppercase text-[10px]">Root Cause</p>
                <p className="mt-1 text-slate-800 leading-relaxed">{alert.root_cause}</p>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
                <p className="font-bold text-slate-500 uppercase text-[10px]">Expected Business Impact</p>
                <p className="mt-1 text-slate-800 leading-relaxed">{alert.business_impact}</p>
              </div>
              <div className="rounded-lg bg-slate-50 border border-slate-200/80 p-3">
                <p className="font-bold text-slate-500 uppercase text-[10px]">AI Natural Language Reasoning</p>
                <p className="mt-1 text-slate-800 leading-relaxed">{alert.ai_explanation}</p>
              </div>
            </div>

            {alert.status !== 'Resolved' && (
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={resolutionDraft[alert.alert_id] || ''}
                  onChange={(e) =>
                    setResolutionDraft((prev) => ({ ...prev, [alert.alert_id]: e.target.value }))
                  }
                  placeholder="Optional maintenance / supervisor resolution note before marking resolved..."
                  className="flex-1 rounded-lg bg-white border border-slate-200 px-3 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:border-blue-500"
                />
              </div>
            )}

            {alert.resolution_notes && alert.status === 'Resolved' && (
              <div className="rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800">
                <strong>Resolution Recorded:</strong> {alert.resolution_notes}
              </div>
            )}

            {/* Recommended Preventive Actions */}
            <div className="pt-2 border-t border-slate-100">
              <p className="text-xs font-bold text-slate-700 mb-2 flex items-center gap-1.5">
                <AlertTriangle className="w-3.5 h-3.5 text-amber-600" />
                Recommended Preventive & Corrective Actions
              </p>
              <div className="space-y-2">
                {alert.recommendations.map((rec) => (
                  <div
                    key={rec.recommendation_id}
                    className="rounded-lg bg-slate-50/80 border border-slate-200/80 px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-3"
                  >
                    <div className="text-xs space-y-0.5 max-w-2xl">
                      <p className="font-semibold text-slate-900">{rec.action}</p>
                      <p className="text-slate-500">
                        Owner: <span className="text-blue-600 font-medium">{rec.owner_role}</span> · Outcome:{' '}
                        <span className="text-slate-700">{rec.expected_outcome}</span>
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      {rec.approval_status === 'Pending' ? (
                        <>
                          {role === 'Plant Manager' ? (
                            <button
                              disabled={busyId === rec.recommendation_id}
                              onClick={() => handleRec(rec.recommendation_id, 'Approved')}
                              className="px-2.5 py-1 rounded bg-emerald-600 hover:bg-emerald-700 text-[11px] font-semibold text-white inline-flex items-center gap-1"
                            >
                              <Check className="w-3 h-3" /> Approve
                            </button>
                          ) : (
                            <span
                              title="Only Plant Manager can approve recommendations"
                              className="px-2 py-1 rounded bg-slate-100 border border-slate-200 text-[10px] font-semibold text-slate-500"
                            >
                              Manager Approval Required
                            </span>
                          )}
                          <button
                            disabled={busyId === rec.recommendation_id}
                            onClick={() => handleRec(rec.recommendation_id, 'Completed')}
                            className="px-2.5 py-1 rounded bg-blue-600 hover:bg-blue-700 text-[11px] font-semibold text-white"
                          >
                            Mark Done
                          </button>
                        </>
                      ) : (
                        <span className="px-2.5 py-1 rounded-full bg-emerald-50 border border-emerald-200 text-[11px] font-semibold text-emerald-700">
                          {rec.approval_status} by {rec.approved_by}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ))}
      </div>

      {/* Audit Trail */}
      <div className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-5 shadow-sm">
        <div className="flex items-center gap-2 mb-3">
          <FileText className="w-4 h-4 text-blue-600" />
          <h2 className="text-sm font-bold text-slate-900">Governance & Action Audit Trail</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500">
                <th className="py-2 pr-4">Time</th>
                <th className="py-2 pr-4">Actor Role</th>
                <th className="py-2 pr-4">Action</th>
                <th className="py-2 pr-4">Target</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {auditLogs.slice(0, 10).map((log) => (
                <tr key={log.log_id} className="text-slate-700">
                  <td className="py-2 pr-4 whitespace-nowrap text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <Clock className="w-3 h-3" />
                      {new Date(log.created_at).toLocaleTimeString()}
                    </span>
                  </td>
                  <td className="py-2 pr-4 font-semibold text-blue-700">
                    {log.actor_role} {log.actor_user_id ? `(${log.actor_user_id})` : ''}
                  </td>
                  <td className="py-2 pr-4 font-mono text-[11px] text-slate-800">{log.action_type}</td>
                  <td className="py-2 pr-4">{log.target_id}</td>
                  <td className="py-2 text-slate-600">{log.details}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
