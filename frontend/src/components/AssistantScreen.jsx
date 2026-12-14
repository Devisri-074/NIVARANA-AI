import React, { useState } from 'react';
import { Bot, Send, Sparkles, User } from 'lucide-react';

const SAMPLE_QUESTIONS = [
  'Which machine has the highest disruption risk?',
  'Why is production decreasing?',
  'Which production line needs immediate attention?',
  'What actions should the maintenance team take?',
  'Are there any material shortages or workforce gaps?',
];

export default function AssistantScreen({ role, onAsk }) {
  const [messages, setMessages] = useState([
    {
      sender: 'ai',
      text: `Hello ${role}. I am **Nivarana AI Assistant**, grounded in live machine telemetry, production logs, material inventory, quality batches, and shift schedules. Ask me anything about plant risk or click a suggested question on the left.`,
      highlights: [],
      source: 'Nivarana Grounded Telemetry',
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);

  const sendQuestion = async (qText) => {
    const trimmed = qText.trim();
    if (!trimmed || loading) return;

    setMessages((prev) => [...prev, { sender: 'user', text: trimmed }]);
    setInput('');
    setLoading(true);
    try {
      const res = await onAsk(trimmed, role);
      setMessages((prev) => [
        ...prev,
        {
          sender: 'ai',
          text: res.answer,
          highlights: res.highlights || [],
          source: res.source,
        },
      ]);
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        { sender: 'ai', text: `Error querying Nivarana AI: ${err.message}`, highlights: [] },
      ]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
      <div className="lg:col-span-4 space-y-4">
        <div className="rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md p-5 shadow-sm">
          <div className="flex items-center gap-2 mb-2">
            <Sparkles className="w-4 h-4 text-blue-600" />
            <h2 className="text-sm font-bold text-slate-900">Suggested Judge Demo Prompts</h2>
          </div>
          <p className="text-xs text-slate-500 mb-3">
            Click any prompt to query live ML risk scores, root causes, and recommended actions.
          </p>
          <div className="space-y-2">
            {SAMPLE_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => sendQuestion(q)}
                className="w-full text-left rounded-lg border border-slate-200 bg-slate-50/70 hover:border-blue-400 hover:bg-blue-50/60 px-3 py-2.5 text-xs font-medium text-slate-700 transition-colors"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="lg:col-span-8 rounded-xl border border-slate-200 bg-white/75 backdrop-blur-md shadow-sm flex flex-col h-[560px]">
        <div className="px-5 py-3.5 border-b border-slate-200 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Bot className="w-4 h-4 text-blue-600" />
            <h2 className="text-sm font-bold text-slate-900">Industrial AI Operations Copilot</h2>
          </div>
          <span className="text-[11px] font-semibold text-emerald-700 bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 rounded-full">
            Live Telemetry Grounded
          </span>
        </div>

        <div className="flex-1 overflow-y-auto p-5 space-y-4 bg-slate-50/40">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex gap-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.sender === 'ai' && (
                <div className="w-7 h-7 rounded-lg bg-blue-50 border border-blue-200 flex items-center justify-center shrink-0">
                  <Bot className="w-4 h-4 text-blue-600" />
                </div>
              )}
              <div
                className={`max-w-[85%] rounded-xl px-4 py-3 text-xs leading-relaxed whitespace-pre-line shadow-sm ${
                  msg.sender === 'user'
                    ? 'bg-blue-600 text-white'
                    : 'bg-white/75 backdrop-blur-md border border-slate-200 text-slate-800'
                }`}
              >
                {msg.text}
                {msg.highlights && msg.highlights.length > 0 && (
                  <div className="mt-3 pt-2 border-t border-slate-100 flex flex-wrap gap-1.5">
                    {msg.highlights.map((h, i) => (
                      <span
                        key={i}
                        className="px-2 py-0.5 rounded bg-blue-50 text-[11px] font-medium text-blue-700 border border-blue-200"
                      >
                        {h}
                      </span>
                    ))}
                  </div>
                )}
              </div>
              {msg.sender === 'user' && (
                <div className="w-7 h-7 rounded-lg bg-indigo-50 border border-indigo-200 flex items-center justify-center shrink-0">
                  <User className="w-4 h-4 text-indigo-600" />
                </div>
              )}
            </div>
          ))}
          {loading && (
            <div className="text-xs text-slate-500 animate-pulse">Analyzing live plant telemetry...</div>
          )}
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendQuestion(input);
          }}
          className="p-3 border-t border-slate-200 bg-white/75 backdrop-blur-md flex items-center gap-2 rounded-b-xl"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about machine risks, production delays, or recommended actions..."
            className="flex-1 rounded-lg bg-slate-50 border border-slate-200 px-3.5 py-2 text-xs text-slate-900 placeholder:text-slate-400 focus:outline-none focus:border-blue-500"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-xs font-semibold text-white inline-flex items-center gap-1.5"
          >
            <Send className="w-3.5 h-3.5" /> Ask AI
          </button>
        </form>
      </div>
    </div>
  );
}
