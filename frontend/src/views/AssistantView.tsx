import { useMutation, useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Bot,
  ChevronDown,
  ChevronRight,
  Clock,
  FileText,
  Globe,
  Lock,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Terminal,
  Zap,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { ApiError, apiClient, type AuthContext } from '../api/client';
import type { AssistantQueryResponse, Persona } from '../api/types';

interface AssistantViewProps {
  auth: AuthContext;
  activePersona: Persona;
}

interface ChatTurn {
  id: string;
  query: string;
  outletId: string;
  preferredLang: 'auto' | 'en' | 'te' | 'hi';
  timestamp: string;
  response?: AssistantQueryResponse;
  rlsError?: {
    status: number;
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
}

interface SamplePrompt {
  id: string;
  label: string;
  badge: string;
  query: string;
  outletId: string;
  preferredLang: 'auto' | 'en' | 'te' | 'hi';
  isSecurityTest?: boolean;
}

const SAMPLE_PROMPTS: SamplePrompt[] = [
  {
    id: 'telugu',
    label: 'Telugu Script',
    badge: 'తెలుగు',
    query: 'ఈ షాప్ కి ఈ నెల ఏ స్కీమ్ ఉంది?',
    outletId: 'OUT_1001',
    preferredLang: 'auto',
  },
  {
    id: 'tenglish',
    label: 'Tenglish',
    badge: 'Code-Mixed',
    query: 'Ee shop ki ee month scheme enti?',
    outletId: 'OUT_1001',
    preferredLang: 'auto',
  },
  {
    id: 'hindi',
    label: 'Hindi',
    badge: 'हिन्दी',
    query: 'इस दुकान के लिए इस महीने कौन सी स्कीम है?',
    outletId: 'OUT_1001',
    preferredLang: 'auto',
  },
  {
    id: 'order-drop',
    label: 'Order Drop Diagnosis',
    badge: 'Diagnostics',
    query: "Why did this outlet's orders drop recently?",
    outletId: 'OUT_1001',
    preferredLang: 'auto',
  },
  {
    id: 'rls-test',
    label: 'Test RLS Security (Ask about REP_102 outlet OUT_2001)',
    badge: 'RLS Guard',
    query: 'What scheme applies to OUT_2001? Show last orders.',
    outletId: 'OUT_2001',
    preferredLang: 'auto',
    isSecurityTest: true,
  },
];

const LANG_LABELS: Record<string, string> = {
  te: 'Telugu (te)',
  hi: 'Hindi (hi)',
  en: 'English (en)',
  auto: 'Auto-Detect',
};

export function AssistantView({ auth, activePersona }: AssistantViewProps) {
  const [outletId, setOutletId] = useState<string>(
    activePersona.user_id === 'REP_102' ? 'OUT_2001' : 'OUT_1001'
  );
  const [preferredLang, setPreferredLang] = useState<'auto' | 'en' | 'te' | 'hi'>('auto');
  const [query, setQuery] = useState<string>('Ee shop ki ee month scheme enti?');
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [expandedInspectors, setExpandedInspectors] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setOutletId(activePersona.user_id === 'REP_102' ? 'OUT_2001' : 'OUT_1001');
  }, [activePersona.user_id]);

  // Fetch rep outlets if role is rep to enrich dropdown
  const visitPlanQuery = useQuery({
    queryKey: ['visit-plan', auth.userId, auth.role, auth.mockMode],
    queryFn: () => apiClient.getVisitPlanToday(auth, 35),
    enabled: auth.role === 'rep',
    retry: false,
  });

  const outletOptions = useMemo(() => {
    const base =
      visitPlanQuery.data?.outlets.slice(0, 8).map((o) => ({
        outlet_id: o.outlet_id,
        label: `${o.outlet_id} · ${o.name} (${o.channel}, ${o.area})`,
      })) ?? [
        { outlet_id: 'OUT_1001', label: 'OUT_1001 · Sri Lakshmi Kirana (kirana, Dilsukhnagar)' },
        { outlet_id: 'OUT_1002', label: 'OUT_1002 · Balaji Super Mart & Bakery (bakery, LB Nagar)' },
        { outlet_id: 'OUT_1004', label: 'OUT_1004 · Raju Pan Palace (pan, Dilsukhnagar)' },
      ];

    const has2001 = base.some((o) => o.outlet_id === 'OUT_2001');
    if (!has2001) {
      base.push({
        outlet_id: 'OUT_2001',
        label: 'OUT_2001 · Krishna Kanth Kirana (REP_102 · RLS Security Test)',
      });
    }
    return base;
  }, [visitPlanQuery.data]);

  const askMutation = useMutation({
    mutationFn: async (vars: {
      q: string;
      targetOutlet: string;
      lang: 'auto' | 'en' | 'te' | 'hi';
    }) => {
      return apiClient.queryAssistant(auth, {
        query: vars.q,
        outlet_id: vars.targetOutlet,
        preferred_lang: vars.lang,
      });
    },
    onSuccess: (data, vars) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      setTurns((prev) => [
        ...prev,
        {
          id,
          query: vars.q,
          outletId: vars.targetOutlet,
          preferredLang: vars.lang,
          timestamp: new Date().toISOString(),
          response: data,
        },
      ]);
      setExpandedInspectors((prev) => ({ ...prev, [id]: true }));
    },
    onError: (err, vars) => {
      const id = `${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      if (err instanceof ApiError) {
        setTurns((prev) => [
          ...prev,
          {
            id,
            query: vars.q,
            outletId: vars.targetOutlet,
            preferredLang: vars.lang,
            timestamp: new Date().toISOString(),
            rlsError: {
              status: err.status,
              code: err.code,
              message: err.message,
              details: err.details,
            },
          },
        ]);
      } else {
        setTurns((prev) => [
          ...prev,
          {
            id,
            query: vars.q,
            outletId: vars.targetOutlet,
            preferredLang: vars.lang,
            timestamp: new Date().toISOString(),
            rlsError: {
              status: 500,
              code: 'REQUEST_FAILED',
              message: err instanceof Error ? err.message : 'Unable to reach assistant endpoint',
            },
          },
        ]);
      }
    },
  });

  const handleSubmit = (
    override?: Partial<{ q: string; targetOutlet: string; lang: 'auto' | 'en' | 'te' | 'hi' }>
  ) => {
    const qText = (override?.q ?? query).trim();
    const targetOutlet = override?.targetOutlet ?? outletId;
    const lang = override?.lang ?? preferredLang;
    if (!qText || askMutation.isPending) return;
    askMutation.mutate({ q: qText, targetOutlet, lang });
  };

  const handleRunSample = (sample: SamplePrompt) => {
    setQuery(sample.query);
    setOutletId(sample.outletId);
    setPreferredLang(sample.preferredLang);
    handleSubmit({
      q: sample.query,
      targetOutlet: sample.outletId,
      lang: sample.preferredLang,
    });
  };

  const toggleInspector = (id: string) => {
    setExpandedInspectors((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="mx-auto max-w-5xl space-y-5">
      {/* Header & Sample Prompt Chips */}
      <div className="apple-card p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-[#0071E3] text-white shadow-sm">
              <Bot className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-[#1D1D1F]">
                Multilingual Field Q&amp;A Assistant
              </h1>
              <p className="mt-0.5 text-xs leading-relaxed text-[#6E6E73]">
                Supports Telugu, Tenglish, Hindi, and English. Discounts are never generated freely —
                every number is filled deterministically from approved{' '}
                <code className="font-mono text-[#1D1D1F]">scheme_rules</code> +{' '}
                <code className="font-mono text-[#1D1D1F]">scheme_slabs</code> under PostgreSQL RLS.
              </p>
            </div>
          </div>

          <div className="inline-flex items-center gap-1.5 rounded-full bg-[#F5F5F7] px-3 py-1.5 text-xs font-medium text-[#1D1D1F] ring-1 ring-black/[0.06]">
            <Lock className="h-3.5 w-3.5 text-[#0071E3]" />
            <span>
              RLS Context:{' '}
              <code className="font-mono font-semibold">{activePersona.user_id}</code>
            </span>
          </div>
        </div>

        {/* 1-Click Sample Prompt Chips */}
        <div className="mt-5">
          <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
            1-Click Demo Prompts
          </div>
          <div className="flex flex-wrap gap-2">
            {SAMPLE_PROMPTS.map((sample) => (
              <button
                key={sample.id}
                type="button"
                disabled={askMutation.isPending}
                onClick={() => handleRunSample(sample)}
                className={`inline-flex min-h-[36px] items-center gap-2 rounded-full border px-3.5 py-1.5 text-xs font-medium transition-all duration-150 ease-apple active:scale-[0.99] disabled:opacity-50 ${
                  sample.isSecurityTest
                    ? 'border-rose-200 bg-rose-50/80 text-rose-800 hover:bg-rose-100/80'
                    : 'border-black/[0.08] bg-[#F5F5F7] text-[#1D1D1F] hover:border-[#0071E3]/40 hover:bg-blue-50/50'
                }`}
              >
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                    sample.isSecurityTest
                      ? 'bg-rose-200/70 text-rose-900'
                      : 'bg-white text-[#0071E3] ring-1 ring-black/[0.05]'
                  }`}
                >
                  {sample.badge}
                </span>
                <span>{sample.label}</span>
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Composer Card */}
      <div className="apple-card p-5">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-12">
          <div className="sm:col-span-8">
            <label
              htmlFor="assistant-outlet-select"
              className="block text-xs font-medium text-[#6E6E73]"
            >
              Target Outlet
            </label>
            <select
              id="assistant-outlet-select"
              value={outletId}
              onChange={(e) => setOutletId(e.target.value)}
              className="mt-1 min-h-[40px] w-full rounded-xl border border-black/[0.1] bg-[#F5F5F7] px-3 text-sm font-medium text-[#1D1D1F] focus:bg-white"
            >
              {outletOptions.map((o) => (
                <option key={o.outlet_id} value={o.outlet_id}>
                  {o.label}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-4">
            <label
              htmlFor="assistant-lang-select"
              className="block text-xs font-medium text-[#6E6E73]"
            >
              Preferred Reply Language
            </label>
            <select
              id="assistant-lang-select"
              value={preferredLang}
              onChange={(e) =>
                setPreferredLang(e.target.value as 'auto' | 'en' | 'te' | 'hi')
              }
              className="mt-1 min-h-[40px] w-full rounded-xl border border-black/[0.1] bg-[#F5F5F7] px-3 text-sm font-medium text-[#1D1D1F] focus:bg-white"
            >
              <option value="auto">Auto-Detect (EN / TE / HI)</option>
              <option value="te">Telugu (te)</option>
              <option value="hi">Hindi (hi)</option>
              <option value="en">English (en)</option>
            </select>
          </div>
        </div>

        <div className="mt-3">
          <label htmlFor="assistant-query-input" className="sr-only">
            Ask a question about schemes or outlet order drop
          </label>
          <div className="relative">
            <textarea
              id="assistant-query-input"
              rows={2}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if ((e.metaKey || e.ctrlKey) && e.key === 'Enter') {
                  e.preventDefault();
                  handleSubmit();
                }
              }}
              placeholder="Ask in Telugu, Tenglish, Hindi, or English... (Cmd/Ctrl + Enter to send)"
              className="w-full resize-none rounded-2xl border border-black/[0.1] bg-[#F5F5F7] p-3.5 pr-32 text-sm leading-relaxed text-[#1D1D1F] placeholder:text-[#86868B] focus:bg-white"
            />
            <button
              type="button"
              disabled={askMutation.isPending || !query.trim()}
              onClick={() => handleSubmit()}
              className="absolute bottom-3 right-3 inline-flex min-h-[38px] items-center gap-1.5 rounded-full bg-[#0071E3] px-4 py-1.5 text-xs font-semibold text-white shadow-sm transition-all duration-150 ease-apple hover:bg-[#0077ED] disabled:opacity-50"
            >
              <Send className="h-3.5 w-3.5" />
              <span>{askMutation.isPending ? 'Thinking...' : 'Ask'}</span>
            </button>
          </div>
          <div className="mt-1.5 flex items-center justify-between text-[11px] text-[#86868B]">
            <span>Press Cmd/Ctrl + Enter to submit</span>
            <span>Endpoint: POST /api/v1/assistant/query</span>
          </div>
        </div>
      </div>

      {/* Conversation Thread */}
      <div className="space-y-4">
        {turns.length === 0 && !askMutation.isPending && (
          <div className="apple-card p-10 text-center">
            <Sparkles className="mx-auto h-7 w-7 text-[#0071E3]" />
            <h3 className="mt-3 text-base font-semibold text-[#1D1D1F]">
              Ask about any outlet&apos;s schemes or order drops
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-[#6E6E73]">
              Click any 1-click prompt chip above to test Telugu, Tenglish, Hindi, safe order-drop
              diagnostics, or cross-rep Row-Level Security enforcement.
            </p>
          </div>
        )}

        {askMutation.isPending && (
          <div className="apple-card animate-pulse p-5">
            <div className="flex items-center gap-2 text-xs font-medium text-[#0071E3]">
              <Bot className="h-4 w-4" />
              <span>Running RLS lock, deterministic rule lookup, and placeholder verification...</span>
            </div>
            <div className="mt-3 h-4 w-3/4 rounded bg-black/[0.06]" />
            <div className="mt-2 h-4 w-1/2 rounded bg-black/[0.06]" />
          </div>
        )}

        {[...turns].reverse().map((turn) => {
          const isOpen = !!expandedInspectors[turn.id];
          const res = turn.response;
          const rlsErr = turn.rlsError;

          return (
            <div key={turn.id} className="apple-card overflow-hidden transition-all duration-200 ease-apple">
              {/* User Question Header */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-black/[0.06] bg-[#FBFBFD] px-5 py-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-md bg-[#1D1D1F] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-white">
                    Rep Query
                  </span>
                  <span className="text-sm font-medium text-[#1D1D1F]">{turn.query}</span>
                </div>
                <span className="rounded-md bg-white px-2 py-0.5 font-mono text-[11px] text-[#6E6E73] ring-1 ring-black/[0.07]">
                  outlet: {turn.outletId}
                </span>
              </div>

              {/* RLS Error Card */}
              {rlsErr && (
                <div className="p-5">
                  <div className="rounded-2xl border border-rose-200 bg-rose-50/70 p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <ShieldAlert className="h-5 w-5 text-rose-600" />
                        <span className="text-sm font-semibold text-rose-950">
                          Blocked by Row-Level Security (HTTP {rlsErr.status})
                        </span>
                      </div>
                      <span className="rounded-md bg-rose-100 px-2.5 py-0.5 font-mono text-xs font-semibold text-rose-800 ring-1 ring-rose-300/70">
                        {rlsErr.code}
                      </span>
                    </div>
                    <p className="mt-2 text-sm text-rose-900">{rlsErr.message}</p>
                    {rlsErr.details && Object.keys(rlsErr.details).length > 0 && (
                      <pre className="mt-3 overflow-x-auto rounded-xl bg-white/80 p-3 font-mono text-xs text-rose-950 ring-1 ring-rose-200">
                        {JSON.stringify(rlsErr.details, null, 2)}
                      </pre>
                    )}
                  </div>
                </div>
              )}

              {/* Grounded AI Answer */}
              {res && (
                <div className="p-5">
                  {/* Metadata Badges */}
                  <div className="mb-3 flex flex-wrap items-center gap-2">
                    <span className="inline-flex items-center gap-1 rounded-full bg-blue-50 px-2.5 py-0.5 text-[11px] font-medium text-[#0071E3] ring-1 ring-blue-200/80">
                      <Globe className="h-3 w-3" />
                      {LANG_LABELS[res.detected_lang] ?? res.detected_lang}
                    </span>
                    <span className="rounded-full bg-[#F5F5F7] px-2.5 py-0.5 font-mono text-[11px] font-medium text-[#1D1D1F] ring-1 ring-black/[0.06]">
                      intent: {res.intent}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-emerald-200/80">
                      <ShieldCheck className="h-3 w-3" />
                      RLS: {res.rls_enforced_rep_id}
                    </span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#F5F5F7] px-2.5 py-0.5 text-[11px] text-[#6E6E73] tabular-nums">
                      <Clock className="h-3 w-3" />
                      {res.latency_ms} ms
                    </span>
                    {res.cache_hit && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-700 ring-1 ring-amber-200">
                        <Zap className="h-3 w-3" />
                        Cache Hit
                      </span>
                    )}
                    {res.fallback_mode && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-medium text-amber-800 ring-1 ring-amber-300">
                        <AlertTriangle className="h-3 w-3" />
                        Deterministic Fallback
                      </span>
                    )}
                  </div>

                  {/* Answer Text */}
                  <p className="text-[15px] leading-relaxed text-[#1D1D1F]">{res.answer}</p>

                  {/* Expandable Trust & Grounding Inspector */}
                  <div className="mt-4 rounded-2xl border border-black/[0.08] bg-[#FBFBFD]">
                    <button
                      type="button"
                      onClick={() => toggleInspector(turn.id)}
                      aria-expanded={isOpen}
                      className="flex w-full items-center justify-between px-4 py-3 text-left text-xs font-semibold text-[#1D1D1F] hover:bg-black/[0.02]"
                    >
                      <span className="flex items-center gap-2">
                        <ShieldCheck className="h-4 w-4 text-[#0071E3]" />
                        <span>Trust &amp; Grounding Inspector</span>
                        <span className="font-normal text-[#6E6E73]">
                          ({res.grounded_schemes.length} scheme
                          {res.grounded_schemes.length === 1 ? '' : 's'} · {res.tool_trace.length}{' '}
                          tool steps · {res.citations.length} citation
                          {res.citations.length === 1 ? '' : 's'})
                        </span>
                      </span>
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4 text-[#6E6E73]" />
                      ) : (
                        <ChevronRight className="h-4 w-4 text-[#6E6E73]" />
                      )}
                    </button>

                    {isOpen && (
                      <div className="space-y-4 border-t border-black/[0.06] p-4 text-xs">
                        {/* RLS + Language Summary */}
                        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                          <div className="rounded-xl bg-white p-3 ring-1 ring-black/[0.06]">
                            <div className="text-[11px] font-medium text-[#86868B]">
                              detected_lang &amp; intent
                            </div>
                            <div className="mt-1 font-mono text-xs font-semibold text-[#1D1D1F]">
                              {res.detected_lang} · {res.intent}
                            </div>
                          </div>
                          <div className="rounded-xl bg-white p-3 ring-1 ring-black/[0.06]">
                            <div className="text-[11px] font-medium text-[#86868B]">
                              rls_enforced_rep_id
                            </div>
                            <div className="mt-1 font-mono text-xs font-semibold text-emerald-700">
                              {res.rls_enforced_rep_id}
                            </div>
                          </div>
                        </div>

                        {/* Placeholder Template vs Filled Values */}
                        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              placeholder_template (LLM Output)
                            </div>
                            <p className="font-mono text-[11px] leading-relaxed text-[#1D1D1F]">
                              {res.placeholder_template || 'N/A'}
                            </p>
                          </div>

                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              filled_values (Python DB Substitution)
                            </div>
                            {Object.keys(res.filled_values).length === 0 ? (
                              <span className="text-[#86868B]">No placeholder values</span>
                            ) : (
                              <dl className="grid grid-cols-2 gap-x-3 gap-y-1.5">
                                {Object.entries(res.filled_values).map(([k, v]) => (
                                  <div key={k} className="contents">
                                    <dt className="truncate font-mono text-[11px] text-[#6E6E73]">
                                      {`{${k}}`}
                                    </dt>
                                    <dd className="truncate font-mono text-[11px] font-semibold text-[#0071E3]">
                                      {String(v)}
                                    </dd>
                                  </div>
                                ))}
                              </dl>
                            )}
                          </div>
                        </div>

                        {/* Order Diagnostics (when applicable) */}
                        {res.order_diagnostics && (
                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              order_diagnostics (Parameterized Tool Output)
                            </div>
                            <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                              {Object.entries(res.order_diagnostics).map(([k, v]) => (
                                <div
                                  key={k}
                                  className="rounded-lg bg-[#F5F5F7] px-3 py-2"
                                >
                                  <div className="font-mono text-[10px] text-[#6E6E73]">{k}</div>
                                  <div className="mt-0.5 font-mono text-[11px] font-medium text-[#1D1D1F] break-words">
                                    {typeof v === 'object' && v !== null
                                      ? JSON.stringify(v)
                                      : String(v)}
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Grounded Schemes & Slabs */}
                        {res.grounded_schemes.length > 0 && (
                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              grounded_schemes &amp; slabs
                            </div>
                            <div className="space-y-2.5">
                              {res.grounded_schemes.map((sch) => (
                                <div
                                  key={sch.scheme_id}
                                  className="rounded-xl border border-black/[0.06] bg-[#FBFBFD] p-3"
                                >
                                  <div className="flex flex-wrap items-center justify-between gap-2">
                                    <div>
                                      <span className="font-semibold text-[#1D1D1F]">
                                        {sch.title}
                                      </span>{' '}
                                      <span className="font-mono text-[11px] text-[#6E6E73]">
                                        ({sch.scheme_id} · v{sch.version})
                                      </span>
                                    </div>
                                    <span className="rounded-md bg-blue-50 px-2 py-0.5 font-mono text-[11px] text-[#0071E3]">
                                      valid_to: {sch.valid_to}
                                    </span>
                                  </div>

                                  <div className="mt-2 overflow-x-auto">
                                    <table className="w-full text-left text-[11px] tabular-nums">
                                      <thead>
                                        <tr className="border-b border-black/[0.06] text-[#86868B]">
                                          <th className="py-1 pr-3 font-medium">Min Qty</th>
                                          <th className="py-1 pr-3 font-medium">Discount %</th>
                                          <th className="py-1 pr-3 font-medium">Free Qty</th>
                                          <th className="py-1 font-medium">Flat ₹</th>
                                        </tr>
                                      </thead>
                                      <tbody className="divide-y divide-black/[0.04]">
                                        {sch.slabs.map((slab, idx) => (
                                          <tr key={idx}>
                                            <td className="py-1 pr-3 font-semibold">
                                              {slab.min_qty}+ cases
                                            </td>
                                            <td className="py-1 pr-3">{slab.discount_pct}%</td>
                                            <td className="py-1 pr-3">{slab.free_qty}</td>
                                            <td className="py-1">₹{slab.flat_amount}</td>
                                          </tr>
                                        ))}
                                      </tbody>
                                    </table>
                                  </div>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}

                        {/* Citations & Tool Trace */}
                        <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              <FileText className="h-3.5 w-3.5" />
                              <span>citations</span>
                            </div>
                            {res.citations.length === 0 ? (
                              <span className="text-[#86868B]">None</span>
                            ) : (
                              <ul className="space-y-1">
                                {res.citations.map((c, idx) => (
                                  <li
                                    key={idx}
                                    className="font-mono text-[11px] text-[#1D1D1F]"
                                  >
                                    • {c}
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>

                          <div className="rounded-xl bg-white p-3.5 ring-1 ring-black/[0.06]">
                            <div className="mb-1.5 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-[#86868B]">
                              <Terminal className="h-3.5 w-3.5" />
                              <span>tool_trace</span>
                            </div>
                            <div className="flex flex-wrap gap-1.5">
                              {res.tool_trace.map((step, idx) => (
                                <span
                                  key={idx}
                                  className="rounded-md bg-[#F5F5F7] px-2 py-1 font-mono text-[11px] text-[#1D1D1F] ring-1 ring-black/[0.06]"
                                >
                                  {idx + 1}. {step}
                                </span>
                              ))}
                            </div>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
