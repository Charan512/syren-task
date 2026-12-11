import {
  BarChart3,
  Bot,
  CheckCircle2,
  ClipboardList,
  Lock,
  ShieldCheck,
  Sparkles,
  WifiOff,
} from 'lucide-react';
import type { HealthResponse, Persona } from '../api/types';

export type TabKey = 'visit-plan' | 'assistant' | 'manager' | 'admin';

interface TopBarProps {
  activeTab: TabKey;
  onTabChange: (tab: TabKey) => void;
  personas: Persona[];
  activePersona: Persona;
  onPersonaChange: (userId: string) => void;
  health?: HealthResponse;
  isOffline: boolean;
  mockMode: boolean;
  onToggleMockMode: () => void;
}

const TABS: {
  key: TabKey;
  label: string;
  icon: typeof ClipboardList;
  allowedRoles: Persona['role'][];
}[] = [
  { key: 'visit-plan', label: 'Visit Plan', icon: ClipboardList, allowedRoles: ['rep'] },
  { key: 'assistant', label: 'AI Assistant', icon: Bot, allowedRoles: ['rep', 'manager', 'admin'] },
  { key: 'manager', label: 'Manager Dashboard', icon: BarChart3, allowedRoles: ['manager', 'admin'] },
  { key: 'admin', label: 'Scheme Admin', icon: ShieldCheck, allowedRoles: ['admin'] },
];

function formatPersonaOption(p: Persona): string {
  if (p.role === 'manager') return `${p.user_id} ${p.name} · Area Manager`;
  if (p.role === 'admin') return `${p.user_id} ${p.name}`;
  return `${p.user_id} ${p.name} · ${p.territory_id}`;
}

export function TopBar({
  activeTab,
  onTabChange,
  personas,
  activePersona,
  onPersonaChange,
  health,
  isOffline,
  mockMode,
  onToggleMockMode,
}: TopBarProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-black/[0.08] bg-white/85 backdrop-blur-xl">
      <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        {/* Brand Mark */}
        <div className="flex items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0071E3] text-white shadow-sm">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-[15px] font-semibold tracking-tight text-[#1D1D1F]">
                FreshFizz
              </span>
              <span className="text-[#86868B]">·</span>
              <span className="text-[14px] font-medium text-[#6E6E73]">
                Smart Sales Assistant
              </span>
            </div>
            <p className="text-[11px] text-[#86868B]">
              Deterministic Rules + Grounded Multilingual AI + RLS
            </p>
          </div>
        </div>

        {/* Navigation Tabs */}
        <nav
          aria-label="Primary sections"
          className="order-3 flex w-full items-center gap-1 overflow-x-auto rounded-xl bg-[#F5F5F7] p-1 lg:order-2 lg:w-auto"
        >
          {TABS.map((tab) => {
            const Icon = tab.icon;
            const isActive = activeTab === tab.key;
            const isAllowed = tab.allowedRoles.includes(activePersona.role);
            return (
              <button
                key={tab.key}
                type="button"
                onClick={() => onTabChange(tab.key)}
                className={`inline-flex min-h-[36px] shrink-0 items-center gap-1.5 rounded-lg px-3 py-1.5 text-[13px] font-medium transition-all duration-150 ease-apple ${
                  isActive
                    ? 'bg-white text-[#1D1D1F] shadow-sm ring-1 ring-black/[0.06]'
                    : 'text-[#6E6E73] hover:text-[#1D1D1F]'
                }`}
              >
                <Icon
                  className={`h-3.5 w-3.5 ${
                    isActive ? 'text-[#0071E3]' : 'text-[#86868B]'
                  }`}
                />
                <span>{tab.label}</span>
                {!isAllowed && (
                  <Lock
                    className="ml-0.5 h-3 w-3 text-[#86868B]"
                    aria-label="Restricted for current role"
                  />
                )}
              </button>
            );
          })}
        </nav>

        {/* Status & Persona Switcher */}
        <div className="order-2 flex items-center gap-2.5 lg:order-3">
          {/* Health Status / Mock Mode Pill */}
          {mockMode ? (
            <button
              type="button"
              onClick={onToggleMockMode}
              title="Click to reconnect to live backend"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-amber-200 bg-amber-50 px-3 py-1 text-xs font-medium text-amber-800 transition-colors hover:bg-amber-100"
            >
              <span className="h-2 w-2 rounded-full bg-amber-500" />
              <span>Mock Mode</span>
            </button>
          ) : isOffline ? (
            <button
              type="button"
              onClick={onToggleMockMode}
              title="Backend offline — click to enable Mock Fallback"
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-red-200 bg-red-50 px-3 py-1 text-xs font-medium text-red-700 transition-colors hover:bg-red-100"
            >
              <WifiOff className="h-3.5 w-3.5" />
              <span>Offline · Use Mock</span>
            </button>
          ) : (
            <div
              title={`DB: ${health?.db ?? 'connected'} · Cache entries: ${health?.cache_entries ?? 0}`}
              className="inline-flex min-h-[36px] items-center gap-1.5 rounded-full border border-emerald-200/80 bg-emerald-50/70 px-3 py-1 text-xs font-medium text-emerald-800"
            >
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />
              <span className="tabular-nums">
                Live · {health?.active_schemes ?? 0} schemes
              </span>
            </div>
          )}

          {/* Persona Switcher */}
          <div className="relative">
            <label htmlFor="persona-switcher" className="sr-only">
              Active User Persona
            </label>
            <select
              id="persona-switcher"
              value={activePersona.user_id}
              onChange={(e) => onPersonaChange(e.target.value)}
              className="min-h-[38px] cursor-pointer rounded-xl border border-black/[0.1] bg-white py-1.5 pl-3 pr-8 text-[13px] font-medium text-[#1D1D1F] shadow-sm transition-colors hover:border-black/20"
            >
              {personas.map((p) => (
                <option key={p.user_id} value={p.user_id}>
                  {formatPersonaOption(p)}
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>
    </header>
  );
}
