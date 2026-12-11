import { ArrowRight, ShieldAlert } from 'lucide-react';
import type { Persona } from '../api/types';

interface AccessRestrictedCardProps {
  title: string;
  description: string;
  errorCode?: string;
  errorMessage?: string;
  suggestedPersonas: Persona[];
  onSwitchPersona: (persona: Persona) => void;
}

export function AccessRestrictedCard({
  title,
  description,
  errorCode,
  errorMessage,
  suggestedPersonas,
  onSwitchPersona,
}: AccessRestrictedCardProps) {
  return (
    <div className="mx-auto mt-10 max-w-xl">
      <div className="apple-card p-8 text-center">
        <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600 ring-1 ring-amber-200/70">
          <ShieldAlert className="h-6 w-6" />
        </div>
        <h2 className="text-xl font-semibold tracking-tight text-[#1D1D1F]">{title}</h2>
        <p className="mt-2 text-sm leading-relaxed text-[#6E6E73]">{description}</p>

        {(errorCode || errorMessage) && (
          <div className="mt-5 rounded-xl border border-black/[0.08] bg-[#F5F5F7] px-4 py-3 text-left">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-medium uppercase tracking-wider text-[#86868B]">
                RBAC Policy Enforcement
              </span>
              {errorCode && (
                <span className="rounded-md bg-red-50 px-2 py-0.5 font-mono text-[11px] font-medium text-red-700 ring-1 ring-red-200/80">
                  {errorCode}
                </span>
              )}
            </div>
            {errorMessage && (
              <p className="mt-1.5 text-xs text-[#1D1D1F]">{errorMessage}</p>
            )}
          </div>
        )}

        {suggestedPersonas.length > 0 && (
          <div className="mt-6 flex flex-wrap items-center justify-center gap-2.5">
            {suggestedPersonas.map((p) => (
              <button
                key={p.user_id}
                type="button"
                onClick={() => onSwitchPersona(p)}
                className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#0071E3] px-4 py-2 text-sm font-medium text-white transition-all duration-150 ease-apple hover:bg-[#0077ED] active:scale-[0.99]"
              >
                <span>
                  Switch to {p.user_id} · {p.name}
                </span>
                <ArrowRight className="h-4 w-4" />
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
