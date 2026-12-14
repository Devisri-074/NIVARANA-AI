import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Bell,
  Cpu,
  Database,
  Factory,
  GitBranch,
  LayoutDashboard,
  LogOut,
  RotateCcw,
  Search,
  ShieldAlert,
  Sparkles,
  Zap,
} from 'lucide-react';
import { api, getAuthToken, setAuthToken, setUnauthorizedHandler } from './api';
import LoginScreen from './components/LoginScreen';
import OverviewScreen from './components/OverviewScreen';
import DisruptionIntelligenceScreen from './components/DisruptionIntelligenceScreen';
import RiskRecommendationsScreen from './components/RiskRecommendationsScreen';
import AssistantScreen from './components/AssistantScreen';
import DataIngestionModal from './components/DataIngestionModal';
import WhatIfSimulatorScreen from './components/WhatIfSimulatorScreen';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'intelligence', label: 'Assets & Telemetry', icon: Activity },
  { id: 'risks', label: 'Alerts & Workflows', icon: ShieldAlert, badgeKey: 'alerts' },
  { id: 'whatif', label: 'What-If & Ripple Sim', icon: GitBranch },
  { id: 'assistant', label: 'AI Insights & Copilot', icon: Sparkles },
];

export default function App() {
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(true);

  const [activeTab, setActiveTab] = useState('overview');
  const [plants, setPlants] = useState([]);
  const [selectedPlant, setSelectedPlant] = useState('PLANT-NORTH');
  const [searchQuery, setSearchQuery] = useState('');
  const [overview, setOverview] = useState(null);
  const [machines, setMachines] = useState([]);
  const [alertsData, setAlertsData] = useState(null);
  const [operations, setOperations] = useState(null);
  const [modelHealth, setModelHealth] = useState(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [ingestOpen, setIngestOpen] = useState(false);
  const [toast, setToast] = useState('');
  const [liveStreaming, setLiveStreaming] = useState(false);

  const showToast = useCallback((msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 4500);
  }, []);

  const handleLogout = useCallback(async () => {
    try {
      if (getAuthToken()) {
        await api.logout();
      }
    } catch {
      // ignore logout network errors
    } finally {
      setLiveStreaming(false);
      setAuthToken(null);
      setUser(null);
      setOverview(null);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      setLiveStreaming(false);
      setAuthToken(null);
      setUser(null);
    });
  }, []);

  // Verify existing JWT on load
  useEffect(() => {
    const token = getAuthToken();
    if (!token) {
      setAuthChecking(false);
      return;
    }
    api
      .me()
      .then((u) => setUser(u))
      .catch(() => setAuthToken(null))
      .finally(() => setAuthChecking(false));
  }, []);

  const loadAll = useCallback(
    async (plantId = selectedPlant) => {
      if (!user) return;
      setLoading(true);
      try {
        setError('');
        const [pl, ov, mc, al, op, mh] = await Promise.all([
          api.getPlants(),
          api.getOverview(plantId),
          api.getMachines(plantId),
          api.getAlerts(plantId),
          api.getOperations(plantId),
          api.getModelHealth(plantId).catch(() => null),
        ]);
        setPlants(pl);
        setOverview(ov);
        setMachines(mc);
        setAlertsData(al);
        setOperations(op);
        setModelHealth(mh);
      } catch (err) {
        setError(err.message || 'Unable to connect to Nivarana AI backend.');
      } finally {
        setLoading(false);
      }
    },
    [user, selectedPlant]
  );

  useEffect(() => {
    if (user) {
      loadAll(selectedPlant);
    }
  }, [user, selectedPlant, loadAll]);

  // Real WebSocket Telemetry Streaming
  useEffect(() => {
    if (!liveStreaming || !user) return undefined;
    const token = getAuthToken();
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${window.location.host}/ws/telemetry/${encodeURIComponent(
      selectedPlant
    )}?token=${encodeURIComponent(token || '')}`;

    const ws = new WebSocket(wsUrl);
    ws.onmessage = async (event) => {
      try {
        const msg = JSON.parse(event.data);
        if (msg.threshold_alerts && msg.threshold_alerts.length > 0) {
          showToast(`ALERT (${msg.data_source}): ${msg.threshold_alerts[0].message}`);
        }
        await loadAll(selectedPlant);
      } catch {
        // ignore parse issues
      }
    };
    ws.onerror = () => {
      setLiveStreaming(false);
      showToast('WebSocket telemetry connection closed.');
    };

    return () => {
      ws.close();
    };
  }, [liveStreaming, user, selectedPlant, loadAll, showToast]);

  const handleLogin = async (email, password) => {
    const res = await api.login(email, password);
    setAuthToken(res.access_token);
    setUser(res.user);
  };

  const handleAlertAction = async (alertId, payload) => {
    await api.actOnAlert(alertId, payload);
    await loadAll(selectedPlant);
    showToast(`Alert ${alertId} updated (${payload.action}).`);
  };

  const handleRecDecision = async (recId, payload) => {
    await api.decideRecommendation(recId, payload);
    await loadAll(selectedPlant);
    showToast(`Recommendation marked ${payload.decision}.`);
  };

  const handleSimulateAnomaly = async () => {
    const targetMachine = selectedPlant === 'PLANT-SOUTH' ? 'M-202' : 'M-102';
    await api.simulateAnomaly({
      plant_id: selectedPlant,
      machine_id: targetMachine,
      temperature: 94.5,
      vibration: 8.9,
      throughput_rate: 72.0,
    });
    await loadAll(selectedPlant);
    showToast(`Simulated overheating & vibration spike on ${targetMachine}. Risk recalculated!`);
  };

  const handleReset = async () => {
    await api.resetDemo();
    await loadAll(selectedPlant);
    showToast('Multi-plant demo datasets & alerts reset to initial state.');
  };

  const handleUploadCsv = async (datasetType, file) => {
    const res = await api.uploadCsv(datasetType, selectedPlant, file);
    await loadAll(selectedPlant);
    return res;
  };

  const handleRetrain = async () => {
    await api.retrainModels();
    await loadAll(selectedPlant);
    showToast('ML ensemble retrained on historical dataset & saved to disk.');
  };

  if (authChecking) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-100 text-sm text-slate-600">
        Verifying session...
      </div>
    );
  }

  if (!user) {
    return <LoginScreen onLogin={handleLogin} />;
  }

  const role = user.role;
  const initials = user.name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();
  const canIngestOrReset = role === 'Plant Manager' || role === 'Production Supervisor';

  return (
    <div
      className="min-h-screen text-slate-900 flex bg-[#041d3c] bg-cover bg-center bg-fixed"
      style={{ backgroundImage: "url('/plant-bg.jpg?v=6')" }}
    >
      {/* Left Sidebar */}
      <aside className="hidden lg:flex w-60 shrink-0 flex-col justify-between bg-sky-50/75 backdrop-blur-md border-r border-cyan-200/60 shadow-lg px-3.5 py-4 sticky top-0 h-screen">
        <div className="space-y-6">
          <div className="flex items-center gap-2.5 px-2">
            <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center shadow-sm">
              <Cpu className="w-4 h-4 text-white" />
            </div>
            <div>
              <span className="text-sm font-extrabold tracking-wide text-slate-900">NIVARANA</span>
              <span className="ml-1 text-[10px] font-bold text-blue-600 bg-blue-50 px-1.5 py-0.5 rounded">AI</span>
            </div>
          </div>

          <nav className="space-y-1">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`w-full flex items-center justify-between px-3 py-2.5 rounded-xl text-xs font-semibold transition-all ${
                    active
                      ? 'bg-gradient-to-r from-blue-600 to-indigo-600 text-white shadow-md'
                      : 'text-slate-700 hover:bg-white/70 hover:text-slate-900'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className={`w-4 h-4 ${active ? 'text-white' : 'text-blue-600'}`} />
                    {item.label}
                  </span>
                  {item.badgeKey === 'alerts' && overview?.active_alerts > 0 && (
                    <span className="px-1.5 py-0.5 rounded-full bg-rose-500 text-white text-[10px] font-bold leading-none">
                      {overview.active_alerts}
                    </span>
                  )}
                </button>
              );
            })}

            {canIngestOrReset && (
              <button
                onClick={() => setIngestOpen(true)}
                className="w-full flex items-center gap-2.5 px-3 py-2.5 rounded-xl text-xs font-semibold text-slate-700 hover:bg-white/70 hover:text-slate-900 transition-all"
              >
                <Database className="w-4 h-4 text-blue-600" />
                Data Ingestion (CSV)
              </button>
            )}
          </nav>
        </div>

        {/* Dynamic Multi-Plant Selector */}
        <div className="space-y-3 border-t border-slate-200/70 pt-4">
          <div>
            <p className="px-1 text-[10px] font-bold uppercase tracking-wider text-slate-500 mb-1.5">
              Active Plant
            </p>
            <div className="flex items-center gap-2 rounded-xl border border-slate-200 bg-white/80 px-2.5 py-2">
              <Factory className="w-4 h-4 text-blue-600 shrink-0" />
              <select
                aria-label="Select Plant"
                value={selectedPlant}
                onChange={(e) => setSelectedPlant(e.target.value)}
                className="w-full bg-transparent text-xs font-semibold text-slate-800 focus:outline-none"
              >
                {plants.length > 0 ? (
                  plants.map((p) => (
                    <option key={p.plant_id} value={p.plant_id}>
                      {p.plant_name}
                    </option>
                  ))
                ) : (
                  <>
                    <option value="PLANT-NORTH">North Plant · Automotive Mfg</option>
                    <option value="PLANT-SOUTH">South Plant · EV Battery</option>
                  </>
                )}
              </select>
            </div>
          </div>

          <div className="px-1 flex items-center gap-2">
            <span
              className={`w-2 h-2 rounded-full shrink-0 ${
                liveStreaming ? 'bg-emerald-500 animate-ping' : 'bg-emerald-500'
              }`}
            />
            <div className="text-[11px] leading-tight">
              <p className="font-semibold text-slate-700">
                {liveStreaming ? 'WS Stream Active' : 'System Status'}
              </p>
              <p className="text-slate-500">
                {liveStreaming ? 'Simulated 3.5s ticks' : 'Saved ML Artifacts Ready'}
              </p>
            </div>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 min-w-0 flex flex-col">
        <header className="sticky top-0 z-20 bg-sky-50/70 backdrop-blur-lg border-b border-sky-200/70 shadow-sm px-4 sm:px-6 py-3">
          <div className="max-w-[1440px] mx-auto flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-base sm:text-lg font-bold text-slate-900 leading-tight">
                AI Industrial Intelligence Platform
              </h1>
              <p className="text-xs text-slate-600">
                {overview?.plant?.plant_name || 'North Plant'} · {overview?.plant?.location || 'Pune, IN'} ·{' '}
                <span className="font-semibold text-blue-700">
                  {liveStreaming ? 'Live WebSocket (Simulated)' : 'Historical / CSV Baseline'}
                </span>
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="relative hidden md:block">
                <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Search assets, alerts, and insights..."
                  className="w-56 rounded-lg bg-white/80 border border-slate-200 pl-8 pr-3 py-1.5 text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:border-blue-400"
                />
              </div>

              <button
                onClick={() => setLiveStreaming((s) => !s)}
                className={`px-3 py-1.5 rounded-lg border text-xs font-semibold inline-flex items-center gap-1.5 transition-colors ${
                  liveStreaming
                    ? 'bg-emerald-50 border-emerald-300 text-emerald-700'
                    : 'bg-white/80 hover:bg-white border-slate-200 text-slate-700'
                }`}
                title="Connect WebSocket live simulated telemetry stream"
              >
                <span
                  className={`w-2 h-2 rounded-full ${
                    liveStreaming ? 'bg-emerald-500 animate-ping' : 'bg-slate-400'
                  }`}
                />
                {liveStreaming ? 'WS Stream: ON' : 'Live WS Stream'}
              </button>

              <button
                onClick={handleSimulateAnomaly}
                className="px-3 py-1.5 rounded-lg bg-amber-50 hover:bg-amber-100 border border-amber-200 text-xs font-semibold text-amber-700 inline-flex items-center gap-1.5 transition-colors"
              >
                <Zap className="w-3.5 h-3.5" /> Simulate Anomaly
              </button>

              {canIngestOrReset && (
                <button
                  onClick={handleReset}
                  className="p-1.5 rounded-lg bg-white/80 hover:bg-white border border-slate-200 text-slate-600"
                  title="Reset demo data"
                >
                  <RotateCcw className="w-4 h-4" />
                </button>
              )}

              <button
                onClick={() => setActiveTab('risks')}
                className="relative p-1.5 rounded-lg bg-white/80 hover:bg-white border border-slate-200 text-slate-600"
                title="View active alerts"
              >
                <Bell className="w-4 h-4" />
                {overview?.active_alerts > 0 && (
                  <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-500 text-white text-[9px] font-bold flex items-center justify-center">
                    {overview.active_alerts}
                  </span>
                )}
              </button>

              {/* Authenticated User Profile + Logout */}
              <div className="flex items-center gap-2 pl-2 border-l border-slate-300/70">
                <div className="text-right leading-tight">
                  <p className="text-xs font-bold text-slate-800">{user.name}</p>
                  <p className="text-[11px] font-semibold text-blue-700">{user.role}</p>
                </div>
                <div className="w-8 h-8 rounded-full bg-gradient-to-br from-blue-600 to-indigo-600 text-white text-xs font-bold flex items-center justify-center shadow-sm">
                  {initials}
                </div>
                <button
                  onClick={handleLogout}
                  className="p-1.5 rounded-lg bg-white/80 hover:bg-rose-50 border border-slate-200 text-slate-600 hover:text-rose-600"
                  title="Sign Out"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            </div>
          </div>

          {/* Mobile Plant & Nav Strip */}
          <div className="lg:hidden flex flex-wrap items-center gap-2 mt-2.5 pt-2 border-t border-slate-200/70">
            <select
              value={selectedPlant}
              onChange={(e) => setSelectedPlant(e.target.value)}
              className="rounded-lg bg-white border border-slate-200 px-2 py-1 text-xs font-semibold"
            >
              {plants.map((p) => (
                <option key={p.plant_id} value={p.plant_id}>
                  {p.plant_name}
                </option>
              ))}
            </select>
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => setActiveTab(item.id)}
                  className={`px-3 py-1.5 rounded-lg text-xs font-semibold inline-flex items-center gap-1.5 whitespace-nowrap ${
                    active ? 'bg-blue-600 text-white' : 'bg-white/80 text-slate-600'
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {item.label}
                </button>
              );
            })}
          </div>
        </header>

        <main className="flex-1 max-w-[1440px] w-full mx-auto px-4 sm:px-6 py-5">
          {toast && (
            <div className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50/95 px-4 py-2.5 text-xs font-medium text-emerald-800 shadow-sm">
              {toast}
            </div>
          )}

          {error && (
            <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50/95 px-4 py-3 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}

          {loading && !overview ? (
            <div className="py-24 text-center text-sm text-white font-semibold">
              Loading Nivarana AI telemetry & ML predictions...
            </div>
          ) : (
            <>
              {activeTab === 'overview' && (
                <OverviewScreen
                  overview={overview}
                  machines={machines}
                  alertsData={alertsData}
                  role={role}
                  onNavigate={setActiveTab}
                  searchQuery={searchQuery}
                />
              )}
              {activeTab === 'intelligence' && (
                <DisruptionIntelligenceScreen
                  machines={machines}
                  operations={operations}
                  modelHealth={modelHealth}
                  role={role}
                  onRetrain={handleRetrain}
                />
              )}
              {activeTab === 'risks' && (
                <RiskRecommendationsScreen
                  alertsData={alertsData}
                  role={role}
                  onAlertAction={handleAlertAction}
                  onRecDecision={handleRecDecision}
                />
              )}
              {activeTab === 'whatif' && <WhatIfSimulatorScreen role={role} plantId={selectedPlant} />}
              {activeTab === 'assistant' && (
                <AssistantScreen
                  role={role}
                  onAsk={(q) => api.askAssistant(q, selectedPlant)}
                />
              )}
            </>
          )}
        </main>
      </div>

      <DataIngestionModal
        isOpen={ingestOpen}
        onClose={() => setIngestOpen(false)}
        preprocessingReport={overview?.preprocessing_report}
        plantId={selectedPlant}
        onUpload={handleUploadCsv}
      />
    </div>
  );
}
