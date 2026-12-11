import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  CheckCircle2,
  FileUp,
  Layers,
  Plus,
  RefreshCw,
  ShieldCheck,
  Sparkles,
  Trash2,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { ApiError, apiClient, type AuthContext } from '../api/client';
import type {
  AdminScheme,
  ApproveSchemeResponse,
  Persona,
  SchemeSlab,
  UploadSchemeRequest,
} from '../api/types';
import { AccessRestrictedCard } from '../components/AccessRestrictedCard';

interface SchemeAdminViewProps {
  auth: AuthContext;
  personas: Persona[];
  onSwitchPersona: (persona: Persona) => void;
}

const DEFAULT_UPLOAD_FORM: UploadSchemeRequest = {
  title: 'Mid-Month Mango Boost',
  circular_id: 'CIR-DEC-2026-CORR-1',
  sku_id: 'SKU_MANGO_250',
  benefit_type: 'free_goods',
  region: 'Telangana',
  excluded_channels: ['pan'],
  valid_from: '2026-12-11',
  valid_to: '2026-12-31',
  supersedes_scheme_id: 'SCH_2026_12_MANGO',
  slabs: [{ min_qty: 10, discount_pct: 0, free_qty: 1, flat_amount: 0 }],
  circular_notes: 'Buy 10 cases Mango 250ml, get 1 case free (kirana & bakery only).',
};

const STATUS_STYLES: Record<AdminScheme['status'], string> = {
  active: 'bg-emerald-50 text-emerald-700 ring-emerald-200/80',
  draft: 'bg-amber-50 text-amber-800 ring-amber-200/80',
  expired: 'bg-slate-100 text-slate-600 ring-slate-200',
};

export function SchemeAdminView({
  auth,
  personas,
  onSwitchPersona,
}: SchemeAdminViewProps) {
  const queryClient = useQueryClient();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [form, setForm] = useState<UploadSchemeRequest>(DEFAULT_UPLOAD_FORM);
  const [lastApproval, setLastApproval] = useState<ApproveSchemeResponse | null>(null);
  const [lastUploadMsg, setLastUploadMsg] = useState<string | null>(null);

  const schemesQuery = useQuery({
    queryKey: ['admin-schemes', auth.userId, auth.role, auth.mockMode],
    queryFn: () => apiClient.getAdminSchemes(auth),
    retry: false,
  });

  // Esc closes upload drawer
  useEffect(() => {
    if (!drawerOpen) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setDrawerOpen(false);
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [drawerOpen]);

  const uploadMutation = useMutation({
    mutationFn: (payload: UploadSchemeRequest) => apiClient.uploadScheme(auth, payload),
    onSuccess: (res) => {
      setDrawerOpen(false);
      setLastUploadMsg(
        `Extracted draft ${res.scheme_id} (v${res.version}) — ready for HITL Approval below.`
      );
      queryClient.invalidateQueries({ queryKey: ['admin-schemes'] });
    },
  });

  const approveMutation = useMutation({
    mutationFn: (schemeId: string) => apiClient.approveScheme(auth, schemeId),
    onSuccess: (res) => {
      setLastApproval(res);
      setLastUploadMsg(null);
      queryClient.invalidateQueries({ queryKey: ['admin-schemes'] });
      queryClient.invalidateQueries({ queryKey: ['health'] });
      queryClient.invalidateQueries({ queryKey: ['visit-plan'] });
    },
  });

  const grouped = useMemo(() => {
    const list = schemesQuery.data?.schemes ?? [];
    return {
      draft: list.filter((s) => s.status === 'draft'),
      active: list.filter((s) => s.status === 'active'),
      expired: list.filter((s) => s.status === 'expired'),
    };
  }, [schemesQuery.data]);

  if (schemesQuery.error instanceof ApiError && schemesQuery.error.status === 403) {
    return (
      <AccessRestrictedCard
        title="Scheme Circular Admin Requires Admin Role"
        description="Uploading monthly/mid-month circulars and publishing approved scheme rules is restricted to Trade Marketing Admins (HITL gate)."
        errorCode={schemesQuery.error.code}
        errorMessage={schemesQuery.error.message}
        suggestedPersonas={personas.filter((p) => p.role === 'admin')}
        onSwitchPersona={onSwitchPersona}
      />
    );
  }

  if (schemesQuery.isLoading) {
    return (
      <div className="space-y-4">
        <div className="apple-card h-20 animate-pulse bg-white/70" />
        <div className="apple-card h-64 animate-pulse bg-white/70" />
      </div>
    );
  }

  if (schemesQuery.isError) {
    const msg =
      schemesQuery.error instanceof Error
        ? schemesQuery.error.message
        : 'Unable to load scheme rules';
    return (
      <div className="apple-card mx-auto mt-8 max-w-lg p-6 text-center">
        <AlertCircle className="mx-auto h-8 w-8 text-rose-500" />
        <h3 className="mt-3 text-base font-semibold text-[#1D1D1F]">
          Failed to load Scheme Admin
        </h3>
        <p className="mt-1 text-sm text-[#6E6E73]">{msg}</p>
        <button
          type="button"
          onClick={() => schemesQuery.refetch()}
          className="mt-4 inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#0071E3] px-4 py-2 text-sm font-medium text-white hover:bg-[#0077ED]"
        >
          <RefreshCw className="h-4 w-4" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  const updateSlab = (idx: number, field: keyof SchemeSlab, val: number) => {
    setForm((prev) => ({
      ...prev,
      slabs: prev.slabs.map((s, i) => (i === idx ? { ...s, [field]: val } : s)),
    }));
  };

  const toggleExcludedChannel = (ch: string) => {
    setForm((prev) => {
      const exists = prev.excluded_channels.includes(ch);
      return {
        ...prev,
        excluded_channels: exists
          ? prev.excluded_channels.filter((c) => c !== ch)
          : [...prev.excluded_channels, ch],
      };
    });
  };

  const renderSchemeGroup = (
    title: string,
    status: AdminScheme['status'],
    items: AdminScheme[]
  ) => (
    <section className="space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <h2 className="text-sm font-semibold text-[#1D1D1F]">{title}</h2>
          <span
            className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ring-1 tabular-nums ${STATUS_STYLES[status]}`}
          >
            {items.length}
          </span>
        </div>
      </div>

      {items.length === 0 ? (
        <div className="apple-card px-5 py-6 text-center text-xs text-[#86868B]">
          No {status} schemes right now.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {items.map((scheme) => (
            <div key={scheme.scheme_id} className="apple-card flex flex-col justify-between p-5">
              <div>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide ring-1 ${
                          STATUS_STYLES[scheme.status]
                        }`}
                      >
                        {scheme.status}
                      </span>
                      <code className="font-mono text-xs font-semibold text-[#1D1D1F]">
                        {scheme.scheme_id}
                      </code>
                      <span className="rounded bg-[#F5F5F7] px-1.5 py-0.5 font-mono text-[11px] text-[#6E6E73]">
                        v{scheme.version}
                      </span>
                    </div>
                    <h3 className="mt-2 text-base font-semibold text-[#1D1D1F]">
                      {scheme.title}
                    </h3>
                  </div>

                  <span className="rounded-lg bg-[#F5F5F7] px-2.5 py-1 font-mono text-[11px] text-[#6E6E73]">
                    {scheme.circular_id}
                  </span>
                </div>

                {/* Metadata Grid */}
                <div className="mt-3 grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
                  <div className="apple-subcard px-3 py-2">
                    <div className="text-[10px] text-[#86868B]">SKU</div>
                    <div className="mt-0.5 font-mono font-medium text-[#1D1D1F]">
                      {scheme.sku_id}
                    </div>
                  </div>
                  <div className="apple-subcard px-3 py-2">
                    <div className="text-[10px] text-[#86868B]">Benefit Type</div>
                    <div className="mt-0.5 font-medium capitalize text-[#1D1D1F]">
                      {scheme.benefit_type.replace('_', ' ')}
                    </div>
                  </div>
                  <div className="apple-subcard px-3 py-2">
                    <div className="text-[10px] text-[#86868B]">Region</div>
                    <div className="mt-0.5 font-medium text-[#1D1D1F]">
                      {scheme.region || 'All'}
                    </div>
                  </div>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-[#6E6E73]">
                  <span>
                    Valid:{' '}
                    <code className="font-mono text-[#1D1D1F]">
                      {scheme.valid_from} → {scheme.valid_to}
                    </code>
                  </span>
                  <span>
                    Excluded:{' '}
                    <span className="font-medium text-[#1D1D1F]">
                      {scheme.excluded_channels.length > 0
                        ? scheme.excluded_channels.join(', ')
                        : 'None'}
                    </span>
                  </span>
                  {scheme.superseded_by && (
                    <span className="text-rose-700">
                      Superseded by{' '}
                      <code className="font-mono font-semibold">{scheme.superseded_by}</code>
                    </span>
                  )}
                  {scheme.supersedes_scheme_id && scheme.status === 'draft' && (
                    <span className="text-amber-700">
                      Supersedes{' '}
                      <code className="font-mono font-semibold">
                        {scheme.supersedes_scheme_id}
                      </code>
                    </span>
                  )}
                </div>

                {scheme.circular_notes && (
                  <p className="mt-2.5 rounded-xl bg-[#F5F5F7] px-3 py-2 text-xs text-[#1D1D1F]">
                    {scheme.circular_notes}
                  </p>
                )}

                {/* Slabs Table */}
                <div className="mt-3 overflow-x-auto rounded-xl border border-black/[0.06]">
                  <table className="w-full text-left text-xs tabular-nums">
                    <thead className="bg-[#FBFBFD] text-[11px] text-[#86868B]">
                      <tr>
                        <th className="px-3 py-2 font-medium">Min Qty</th>
                        <th className="px-3 py-2 font-medium">Discount %</th>
                        <th className="px-3 py-2 font-medium">Free Qty</th>
                        <th className="px-3 py-2 font-medium">Flat ₹</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-black/[0.05]">
                      {scheme.slabs.map((slab, i) => (
                        <tr key={i} className="bg-white">
                          <td className="px-3 py-2 font-semibold text-[#1D1D1F]">
                            {slab.min_qty}+ cases
                          </td>
                          <td className="px-3 py-2">{slab.discount_pct}%</td>
                          <td className="px-3 py-2">{slab.free_qty}</td>
                          <td className="px-3 py-2">₹{slab.flat_amount}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {scheme.status === 'draft' && (
                <div className="mt-4 flex items-center justify-between gap-3 border-t border-black/[0.06] pt-3.5">
                  <span className="text-[11px] text-amber-800">
                    Hidden from reps until HITL approved
                  </span>
                  <button
                    type="button"
                    disabled={approveMutation.isPending}
                    onClick={() => approveMutation.mutate(scheme.scheme_id)}
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-full bg-[#0071E3] px-4 py-1.5 text-xs font-semibold text-white shadow-sm transition-all duration-150 ease-apple hover:bg-[#0077ED] disabled:opacity-50"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    <span>
                      {approveMutation.isPending ? 'Publishing...' : 'Approve & Publish'}
                    </span>
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </section>
  );

  return (
    <div className="space-y-6">
      {/* Header Bar */}
      <div className="apple-card flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div>
          <div className="flex items-center gap-2">
            <Layers className="h-5 w-5 text-[#0071E3]" />
            <h1 className="text-lg font-semibold tracking-tight text-[#1D1D1F]">
              Scheme Rules &amp; Circular HITL Governance
            </h1>
          </div>
          <p className="mt-0.5 text-xs text-[#6E6E73]">
            Structured <code className="font-mono text-[#1D1D1F]">scheme_rules</code> +{' '}
            <code className="font-mono text-[#1D1D1F]">scheme_slabs</code>. Approving a mid-month
            correction expires the superseded rule and purges Redis cache immediately.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setDrawerOpen(true)}
          className="inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#0071E3] px-4 py-2 text-sm font-medium text-white shadow-sm transition-all duration-150 ease-apple hover:bg-[#0077ED]"
        >
          <FileUp className="h-4 w-4" />
          <span>Upload Mid-Month / Monthly Circular</span>
        </button>
      </div>

      {/* Upload Confirmation */}
      {lastUploadMsg && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-950">
          <div className="flex items-center gap-2">
            <Sparkles className="h-4 w-4 text-amber-700" />
            <span className="font-medium">{lastUploadMsg}</span>
          </div>
          <button
            type="button"
            onClick={() => setLastUploadMsg(null)}
            className="rounded-lg p-1 text-amber-700 hover:bg-amber-200/50"
            aria-label="Dismiss notice"
          >
            <X className="h-3.5 w-3.5" />
          </button>
        </div>
      )}

      {/* Approval Confirmation Banner */}
      {lastApproval && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/80 p-4 text-emerald-950">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <CheckCircle2 className="h-5 w-5 text-emerald-600" />
              <span className="text-sm font-semibold">
                Published <code className="font-mono">{lastApproval.scheme_id}</code> (status:{' '}
                {lastApproval.status})
              </span>
            </div>
            <button
              type="button"
              onClick={() => setLastApproval(null)}
              className="rounded-lg p-1 text-emerald-800 hover:bg-emerald-200/50"
              aria-label="Dismiss approval banner"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
          <div className="mt-2 flex flex-wrap gap-3 text-xs">
            <span className="rounded-lg bg-white/90 px-3 py-1.5 ring-1 ring-emerald-200">
              Expired Old Scheme:{' '}
              <code className="font-mono font-semibold text-rose-700">
                {lastApproval.expired_scheme_id ?? 'None'}
              </code>
            </span>
            <span className="rounded-lg bg-white/90 px-3 py-1.5 ring-1 ring-emerald-200 tabular-nums">
              Redis Cache Keys Cleared:{' '}
              <strong className="font-mono text-[#0071E3]">
                {lastApproval.cache_cleared_keys}
              </strong>
            </span>
          </div>
        </div>
      )}

      {approveMutation.isError && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          {approveMutation.error instanceof Error
            ? approveMutation.error.message
            : 'Approval failed'}
        </div>
      )}

      {/* Grouped Schemes: Draft first (if any), Active, Expired */}
      {grouped.draft.length > 0 &&
        renderSchemeGroup('Draft (Pending HITL Approval)', 'draft', grouped.draft)}
      {renderSchemeGroup('Active Schemes', 'active', grouped.active)}
      {grouped.expired.length > 0 &&
        renderSchemeGroup('Expired / Superseded Schemes', 'expired', grouped.expired)}
      {grouped.draft.length === 0 &&
        renderSchemeGroup('Draft (Pending HITL Approval)', 'draft', [])}

      {/* Upload Circular Slide-Over Drawer */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 flex justify-end bg-black/25 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="upload-drawer-title"
        >
          <div className="flex h-full w-full max-w-xl flex-col bg-white shadow-2xl">
            <div className="flex items-center justify-between border-b border-black/[0.08] px-6 py-4">
              <div>
                <h2
                  id="upload-drawer-title"
                  className="text-base font-semibold text-[#1D1D1F]"
                >
                  Upload Mid-Month / Monthly Circular
                </h2>
                <p className="text-xs text-[#6E6E73]">
                  Creates a <code className="font-mono">draft</code> scheme for HITL review
                </p>
              </div>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                className="rounded-full p-2 text-[#6E6E73] hover:bg-[#F5F5F7] hover:text-[#1D1D1F]"
                aria-label="Close drawer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form
              onSubmit={(e) => {
                e.preventDefault();
                uploadMutation.mutate(form);
              }}
              className="flex-1 space-y-4 overflow-y-auto px-6 py-5 text-xs"
            >
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div className="sm:col-span-2">
                  <label className="block font-medium text-[#6E6E73]">Scheme Title</label>
                  <input
                    required
                    type="text"
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 text-sm text-[#1D1D1F]"
                  />
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">Circular ID</label>
                  <input
                    required
                    type="text"
                    value={form.circular_id}
                    onChange={(e) => setForm({ ...form, circular_id: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 font-mono text-xs text-[#1D1D1F]"
                  />
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">SKU ID</label>
                  <input
                    required
                    type="text"
                    value={form.sku_id}
                    onChange={(e) => setForm({ ...form, sku_id: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 font-mono text-xs text-[#1D1D1F]"
                  />
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">Benefit Type</label>
                  <select
                    value={form.benefit_type}
                    onChange={(e) =>
                      setForm({
                        ...form,
                        benefit_type: e.target.value as UploadSchemeRequest['benefit_type'],
                      })
                    }
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 text-xs font-medium text-[#1D1D1F]"
                  >
                    <option value="free_goods">free_goods (Buy X Get Y)</option>
                    <option value="percentage">percentage (% Tiered Slab)</option>
                    <option value="flat_amount">flat_amount (Flat ₹/case)</option>
                  </select>
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">Region</label>
                  <input
                    required
                    type="text"
                    value={form.region}
                    onChange={(e) => setForm({ ...form, region: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 text-xs text-[#1D1D1F]"
                  />
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">Valid From</label>
                  <input
                    required
                    type="date"
                    value={form.valid_from}
                    onChange={(e) => setForm({ ...form, valid_from: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 font-mono text-xs text-[#1D1D1F]"
                  />
                </div>

                <div>
                  <label className="block font-medium text-[#6E6E73]">Valid To</label>
                  <input
                    required
                    type="date"
                    value={form.valid_to}
                    onChange={(e) => setForm({ ...form, valid_to: e.target.value })}
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 font-mono text-xs text-[#1D1D1F]"
                  />
                </div>

                <div className="sm:col-span-2">
                  <label className="block font-medium text-[#6E6E73]">
                    Supersedes Scheme ID (Optional — expires old rule on approval)
                  </label>
                  <input
                    type="text"
                    value={form.supersedes_scheme_id ?? ''}
                    onChange={(e) =>
                      setForm({ ...form, supersedes_scheme_id: e.target.value || null })
                    }
                    className="mt-1 min-h-[38px] w-full rounded-xl border border-black/[0.1] px-3 font-mono text-xs text-[#1D1D1F]"
                  />
                </div>

                <div className="sm:col-span-2">
                  <span className="block font-medium text-[#6E6E73]">Excluded Channels</span>
                  <div className="mt-1.5 flex gap-2">
                    {['kirana', 'bakery', 'pan'].map((ch) => {
                      const active = form.excluded_channels.includes(ch);
                      return (
                        <button
                          key={ch}
                          type="button"
                          onClick={() => toggleExcludedChannel(ch)}
                          className={`rounded-full px-3 py-1 text-xs font-medium capitalize ring-1 transition-colors ${
                            active
                              ? 'bg-rose-50 text-rose-700 ring-rose-300'
                              : 'bg-[#F5F5F7] text-[#6E6E73] ring-black/[0.06]'
                          }`}
                        >
                          {active ? `Excluded: ${ch}` : ch}
                        </button>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Slabs Editor */}
              <div className="rounded-2xl border border-black/[0.08] bg-[#FBFBFD] p-4">
                <div className="mb-2 flex items-center justify-between">
                  <span className="font-semibold text-[#1D1D1F]">Scheme Slabs</span>
                  <button
                    type="button"
                    onClick={() =>
                      setForm((prev) => ({
                        ...prev,
                        slabs: [
                          ...prev.slabs,
                          { min_qty: 25, discount_pct: 0, free_qty: 3, flat_amount: 0 },
                        ],
                      }))
                    }
                    className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 text-[11px] font-medium text-[#0071E3] ring-1 ring-black/[0.08] hover:bg-blue-50"
                  >
                    <Plus className="h-3 w-3" />
                    Add Slab
                  </button>
                </div>

                <div className="space-y-2">
                  {form.slabs.map((slab, idx) => (
                    <div key={idx} className="grid grid-cols-5 items-end gap-2">
                      <div>
                        <label className="block text-[10px] text-[#86868B]">Min Qty</label>
                        <input
                          type="number"
                          min={1}
                          value={slab.min_qty}
                          onChange={(e) =>
                            updateSlab(idx, 'min_qty', Math.max(1, Number(e.target.value)))
                          }
                          className="mt-0.5 h-8 w-full rounded-lg border border-black/[0.1] bg-white px-2 font-mono tabular-nums"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-[#86868B]">Disc %</label>
                        <input
                          type="number"
                          step="0.5"
                          min={0}
                          value={slab.discount_pct}
                          onChange={(e) =>
                            updateSlab(idx, 'discount_pct', Math.max(0, Number(e.target.value)))
                          }
                          className="mt-0.5 h-8 w-full rounded-lg border border-black/[0.1] bg-white px-2 font-mono tabular-nums"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-[#86868B]">Free Qty</label>
                        <input
                          type="number"
                          min={0}
                          value={slab.free_qty}
                          onChange={(e) =>
                            updateSlab(idx, 'free_qty', Math.max(0, Number(e.target.value)))
                          }
                          className="mt-0.5 h-8 w-full rounded-lg border border-black/[0.1] bg-white px-2 font-mono tabular-nums"
                        />
                      </div>
                      <div>
                        <label className="block text-[10px] text-[#86868B]">Flat ₹</label>
                        <input
                          type="number"
                          min={0}
                          value={slab.flat_amount}
                          onChange={(e) =>
                            updateSlab(idx, 'flat_amount', Math.max(0, Number(e.target.value)))
                          }
                          className="mt-0.5 h-8 w-full rounded-lg border border-black/[0.1] bg-white px-2 font-mono tabular-nums"
                        />
                      </div>
                      <div className="flex justify-end">
                        {form.slabs.length > 1 && (
                          <button
                            type="button"
                            onClick={() =>
                              setForm((prev) => ({
                                ...prev,
                                slabs: prev.slabs.filter((_, i) => i !== idx),
                              }))
                            }
                            className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                            aria-label="Remove slab"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              <div>
                <label className="block font-medium text-[#6E6E73]">
                  Circular Notes / Extracted Text Clause
                </label>
                <textarea
                  rows={3}
                  value={form.circular_notes}
                  onChange={(e) => setForm({ ...form, circular_notes: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-black/[0.1] p-3 text-xs leading-relaxed text-[#1D1D1F]"
                />
              </div>

              {uploadMutation.isError && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-rose-800">
                  {uploadMutation.error instanceof Error
                    ? uploadMutation.error.message
                    : 'Upload failed'}
                </div>
              )}

              <div className="flex items-center justify-end gap-2.5 border-t border-black/[0.08] pt-4">
                <button
                  type="button"
                  onClick={() => setDrawerOpen(false)}
                  className="min-h-[40px] rounded-full border border-black/[0.12] px-4 py-2 text-xs font-medium text-[#1D1D1F] hover:bg-[#F5F5F7]"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploadMutation.isPending}
                  className="min-h-[40px] rounded-full bg-[#0071E3] px-5 py-2 text-xs font-semibold text-white shadow-sm hover:bg-[#0077ED] disabled:opacity-50"
                >
                  {uploadMutation.isPending ? 'Extracting Draft...' : 'Create Draft Scheme'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
