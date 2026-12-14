import React, { useState } from 'react';
import { Cpu, KeyRound, Lock, Mail, ShieldCheck } from 'lucide-react';

const DEMO_ACCOUNTS = [
  {
    name: 'Ananya Rao',
    role: 'Plant Manager',
    email: 'ananya.rao@nivarana.ai',
    pwd: 'Plant@123',
    badge: 'Full Access + Approvals',
  },
  {
    name: 'Vikram Mehta',
    role: 'Production Supervisor',
    email: 'vikram.mehta@nivarana.ai',
    pwd: 'Super@123',
    badge: 'Line Ops + CSV + Escalate',
  },
  {
    name: 'Karthik Nair',
    role: 'Maintenance Engineer',
    email: 'karthik.nair@nivarana.ai',
    pwd: 'Maint@123',
    badge: 'Alerts + Maintenance',
  },
];

export default function LoginScreen({ onLogin }) {
  const [email, setEmail] = useState('ananya.rao@nivarana.ai');
  const [password, setPassword] = useState('Plant@123');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      await onLogin(email, password);
    } catch (err) {
      setError(err.message || 'Authentication failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      className="min-h-screen flex items-center justify-center p-4 bg-[#041d3c] bg-cover bg-center"
      style={{ backgroundImage: "url('/plant-bg.jpg?v=6')" }}
    >
      <div className="w-full max-w-md rounded-2xl bg-sky-50/90 backdrop-blur-lg border border-cyan-200/80 shadow-2xl p-6 sm:p-8 space-y-6">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-600 to-indigo-600 flex items-center justify-center shadow-md">
            <Cpu className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-1.5">
              <h1 className="text-lg font-extrabold tracking-wide text-slate-900">NIVARANA</h1>
              <span className="text-[11px] font-bold text-blue-700 bg-blue-100 px-1.5 py-0.5 rounded">AI</span>
            </div>
            <p className="text-xs text-slate-600">Industrial Disruption Early Warning Platform</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Work Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-xl bg-white border border-slate-300 pl-9 pr-3 py-2 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
                placeholder="name@nivarana.ai"
              />
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-xl bg-white border border-slate-300 pl-9 pr-3 py-2 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>

          {error && (
            <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-xs font-medium text-rose-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 hover:from-blue-700 hover:to-indigo-700 text-xs font-bold text-white shadow-md inline-flex items-center justify-center gap-2 transition-all"
          >
            <KeyRound className="w-4 h-4" />
            {loading ? 'Signing in...' : 'Sign In with JWT Security'}
          </button>
        </form>

        <div className="pt-4 border-t border-slate-200/80 space-y-2">
          <p className="text-[11px] font-bold uppercase tracking-wider text-slate-500 flex items-center gap-1.5">
            <ShieldCheck className="w-3.5 h-3.5 text-blue-600" />
            Quick-Fill Role Demo Credentials
          </p>
          <div className="space-y-1.5">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.pwd);
                }}
                className="w-full text-left rounded-lg bg-white/80 hover:bg-blue-50 border border-slate-200 px-3 py-2 flex items-center justify-between transition-colors"
              >
                <div>
                  <p className="text-xs font-bold text-slate-800">{acc.role}</p>
                  <p className="text-[10px] text-slate-500">{acc.email}</p>
                </div>
                <span className="text-[10px] font-semibold text-blue-700 bg-blue-50 px-2 py-0.5 rounded border border-blue-200">
                  {acc.badge}
                </span>
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
