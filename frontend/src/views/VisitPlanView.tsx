import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  AlertCircle,
  CheckCircle2,
  Database,
  HardDriveDownload,
  PackageCheck,
  RefreshCw,
  RotateCcw,
  Search,
  ShoppingBag,
  Sparkles,
  Tag,
  TrendingDown,
  Zap,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { ApiError, apiClient, type AuthContext } from '../api/client';
import type {
  CreateOrderResponse,
  Persona,
  RecommendedSku,
  VisitOutlet,
  VisitPlanResponse,
} from '../api/types';
import { AccessRestrictedCard } from '../components/AccessRestrictedCard';
import { formatINR, formatNumber, formatTimeShort, generateClientOrderId, humanizeTag } from '../utils/format';

interface VisitPlanViewProps {
  auth: AuthContext;
  personas: Persona[];
  onSwitchPersona: (persona: Persona) => void;
  onOrderPlaced?: () => void;
}

const REASON_BADGE_STYLES: Record<string, string> = {
  overdue_reorder: 'bg-amber-50 text-amber-700 ring-amber-200/80',
  order_drop: 'bg-rose-50 text-rose-700 ring-rose-200/80',
  active_scheme: 'bg-blue-50 text-[#0071E3] ring-blue-200/80',
};

const PITCH_SIGNAL_LABELS: Record<string, string> = {
  bought_before_overdue: 'Bought Before · Overdue',
  similar_outlet_top_seller: 'Nearby Top Seller',
  active_scheme: 'Active Scheme Match',
};

function estimateSlabHint(sku: RecommendedSku | undefined, qty: number): string {
  if (!sku || !sku.scheme_summary) {
    return 'Standard catalog pricing (no active scheme on this SKU/channel).';
  }
  const s = sku.scheme_summary.toLowerCase();
  if (s.includes('25+') && qty >= 25) {
    return 'Qualifies for top tier (25+ cases · 8% slab discount).';
  }
  if (s.includes('10+') && qty >= 10) {
    if (s.includes('free')) {
      return `Qualifies for free-goods slab (${Math.floor(qty / 10)} free case${Math.floor(qty / 10) > 1 ? 's' : ''}).`;
    }
    if (s.includes('25+')) {
      const needed = 25 - qty;
      return `Qualifies for 5% slab (add ${needed} more case${needed > 1 ? 's' : ''} for 8% tier!).`;
    }
    return 'Qualifies for 10+ cases scheme tier.';
  }
  if (s.includes('15+') && qty >= 15) {
    return 'Qualifies for 15+ cases flat per-case rebate.';
  }
  if (s.includes('10+') && qty < 10) {
    return `Add ${10 - qty} more case${10 - qty > 1 ? 's' : ''} to unlock minimum scheme slab (10+ cases).`;
  }
  return sku.scheme_summary;
}

export function VisitPlanView({
  auth,
  personas,
  onSwitchPersona,
  onOrderPlaced,
}: VisitPlanViewProps) {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState('');
  const [reasonFilter, setReasonFilter] = useState<string>('all');
  const [selectedOutletId, setSelectedOutletId] = useState<string | null>(null);
  const [selectedSkuId, setSelectedSkuId] = useState<string>('');
  const [orderQty, setOrderQty] = useState<number>(25);
  const [clientOrderId, setClientOrderId] = useState<string>(() => generateClientOrderId());
  const [lastReceipt, setLastReceipt] = useState<CreateOrderResponse | null>(null);
  const [offlineSavedAt, setOfflineSavedAt] = useState<string | null>(null);

  const visitPlanQuery = useQuery({
    queryKey: ['visit-plan', auth.userId, auth.role, auth.mockMode],
    queryFn: () => apiClient.getVisitPlanToday(auth, 35),
    retry: false,
  });

  // Save locally for genuine offline-ready indicator
  useEffect(() => {
    if (visitPlanQuery.data) {
      const storageKey = `freshfizz:visit-plan:${visitPlanQuery.data.rep_id}`;
      const savedAt = new Date().toISOString();
      try {
        localStorage.setItem(
          storageKey,
          JSON.stringify({ savedAt, data: visitPlanQuery.data })
        );
        setOfflineSavedAt(savedAt);
      } catch {
        // Ignore storage quota errors
      }
    }
  }, [visitPlanQuery.data]);

  const plan: VisitPlanResponse | undefined = visitPlanQuery.data;

  const filteredOutlets = useMemo(() => {
    if (!plan) return [];
    const q = search.trim().toLowerCase();
    return plan.outlets.filter((o) => {
      const matchesReason = reasonFilter === 'all' || o.reason_tags.includes(reasonFilter);
      if (!matchesReason) return false;
      if (!q) return true;
      return (
        o.name.toLowerCase().includes(q) ||
        o.outlet_id.toLowerCase().includes(q) ||
        o.area.toLowerCase().includes(q) ||
        o.channel.toLowerCase().includes(q)
      );
    });
  }, [plan, search, reasonFilter]);

  const selectedOutlet: VisitOutlet | undefined = useMemo(() => {
    if (!filteredOutlets.length) return plan?.outlets[0];
    return (
      filteredOutlets.find((o) => o.outlet_id === selectedOutletId) ?? filteredOutlets[0]
    );
  }, [filteredOutlets, plan, selectedOutletId]);

  // Sync SKU & qty when outlet changes
  useEffect(() => {
    if (!selectedOutlet) return;
    const topSku = selectedOutlet.recommended_skus[0];
    if (topSku) {
      setSelectedSkuId(topSku.sku_id);
      setOrderQty(topSku.suggested_qty);
    }
    setClientOrderId(generateClientOrderId());
    setLastReceipt(null);
  }, [selectedOutlet?.outlet_id]);

  const activeSku: RecommendedSku | undefined = useMemo(() => {
    if (!selectedOutlet) return undefined;
    return (
      selectedOutlet.recommended_skus.find((s) => s.sku_id === selectedSkuId) ??
      selectedOutlet.recommended_skus[0]
    );
  }, [selectedOutlet, selectedSkuId]);

  const orderMutation = useMutation({
    mutationFn: (payload: {
      client_order_id: string;
      outlet_id: string;
      sku_id: string;
      qty: number;
      applied_scheme_id?: string | null;
    }) =>
      apiClient.createOrder(auth, {
        client_order_id: payload.client_order_id,
        outlet_id: payload.outlet_id,
        items: [
          {
            sku_id: payload.sku_id,
            qty: payload.qty,
            applied_scheme_id: payload.applied_scheme_id ?? null,
          },
        ],
      }),
    onSuccess: (res) => {
      setLastReceipt(res);
      queryClient.invalidateQueries({ queryKey: ['manager-summary'] });
      onOrderPlaced?.();
    },
  });

  // RBAC restriction handling
  if (visitPlanQuery.error instanceof ApiError && visitPlanQuery.error.status === 403) {
    return (
      <AccessRestrictedCard
        title="Daily Visit Plan is Rep-Scoped"
        description="Only field sales reps have personal 30–40 outlet daily visit plans generated by the 6:00 AM beat scorer."
        errorCode={visitPlanQuery.error.code}
        errorMessage={visitPlanQuery.error.message}
        suggestedPersonas={personas.filter((p) => p.role === 'rep')}
        onSwitchPersona={onSwitchPersona}
      />
    );
  }

  if (visitPlanQuery.isLoading) {
    return (
      <div className="space-y-4">
        <div className="apple-card h-20 animate-pulse bg-white/70" />
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
          <div className="apple-card h-[540px] animate-pulse bg-white/70 lg:col-span-5 xl:col-span-4" />
          <div className="apple-card h-[540px] animate-pulse bg-white/70 lg:col-span-7 xl:col-span-8" />
        </div>
      </div>
    );
  }

  if (visitPlanQuery.isError || !plan) {
    const errMsg =
      visitPlanQuery.error instanceof Error
        ? visitPlanQuery.error.message
        : 'Unable to load visit plan';
    return (
      <div className="apple-card mx-auto mt-8 max-w-lg p-6 text-center">
        <AlertCircle className="mx-auto h-8 w-8 text-rose-500" />
        <h3 className="mt-3 text-base font-semibold text-[#1D1D1F]">
          Could not load Today&apos;s Visit Plan
        </h3>
        <p className="mt-1 text-sm text-[#6E6E73]">{errMsg}</p>
        <button
          type="button"
          onClick={() => visitPlanQuery.refetch()}
          className="mt-4 inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#0071E3] px-4 py-2 text-sm font-medium text-white hover:bg-[#0077ED]"
        >
          <RefreshCw className="h-4 w-4" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  const handlePlaceOrder = (replayId?: string) => {
    if (!selectedOutlet || !activeSku) return;
    const idToUse = replayId ?? clientOrderId;
    orderMutation.mutate({
      client_order_id: idToUse,
      outlet_id: selectedOutlet.outlet_id,
      sku_id: activeSku.sku_id,
      qty: Math.max(1, orderQty),
      applied_scheme_id: activeSku.scheme_id,
    });
  };

  return (
    <div className="space-y-5">
      {/* Header Summary Bar */}
      <div className="apple-card flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-lg font-semibold tracking-tight text-[#1D1D1F]">
              Today&apos;s Visit Plan
            </h1>
            <span className="rounded-full bg-[#F5F5F7] px-2.5 py-0.5 font-mono text-xs font-medium text-[#1D1D1F] ring-1 ring-black/[0.06]">
              {plan.territory_id}
            </span>
            <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-medium text-[#0071E3] ring-1 ring-blue-200/80 tabular-nums">
              {plan.selected_count} selected from {plan.beat_total_outlets}-outlet beat
            </span>
          </div>
          <p className="text-xs text-[#6E6E73]">
            Pre-dawn 6:00 AM deterministic beat scoring · Plan Date{' '}
            <span className="font-mono text-[#1D1D1F]">{plan.plan_date}</span> · Generated{' '}
            <span className="tabular-nums">{formatTimeShort(plan.generated_at)}</span>
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ring-1 ${
              plan.cache_hit
                ? 'bg-emerald-50/80 text-emerald-700 ring-emerald-200/80'
                : 'bg-slate-50 text-slate-700 ring-slate-200'
            }`}
          >
            <Zap className="h-3.5 w-3.5" />
            <span>{plan.cache_hit ? 'Redis Cache Hit (<50ms)' : 'Freshly Scored'}</span>
          </div>
          <div
            title={offlineSavedAt ? `Cached locally at ${formatTimeShort(offlineSavedAt)}` : 'Stored in local device cache'}
            className="inline-flex items-center gap-1.5 rounded-full bg-[#F5F5F7] px-3 py-1 text-xs font-medium text-[#1D1D1F] ring-1 ring-black/[0.06]"
          >
            <HardDriveDownload className="h-3.5 w-3.5 text-[#0071E3]" />
            <span>Offline-Ready</span>
          </div>
        </div>
      </div>

      {/* Master-Detail Workspace */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Master: Ranked Outlet List */}
        <section className="apple-card flex flex-col overflow-hidden lg:col-span-5 xl:col-span-4">
          <div className="border-b border-black/[0.06] p-4 space-y-3">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#86868B]" />
              <input
                type="search"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                placeholder="Search outlet, area, or OUT_ID..."
                aria-label="Search outlets"
                className="min-h-[40px] w-full rounded-xl border border-black/[0.08] bg-[#F5F5F7] pl-9 pr-3 text-sm text-[#1D1D1F] placeholder:text-[#86868B] focus:bg-white"
              />
            </div>

            <div className="flex flex-wrap gap-1.5">
              {[
                { key: 'all', label: `All (${plan.outlets.length})` },
                { key: 'overdue_reorder', label: 'Overdue' },
                { key: 'order_drop', label: 'Order Drop' },
                { key: 'active_scheme', label: 'Active Scheme' },
              ].map((chip) => {
                const active = reasonFilter === chip.key;
                return (
                  <button
                    key={chip.key}
                    type="button"
                    onClick={() => setReasonFilter(chip.key)}
                    className={`rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors duration-150 ${
                      active
                        ? 'bg-[#0071E3] text-white'
                        : 'bg-[#F5F5F7] text-[#6E6E73] hover:bg-black/[0.06] hover:text-[#1D1D1F]'
                    }`}
                  >
                    {chip.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="max-h-[640px] divide-y divide-black/[0.05] overflow-y-auto">
            {filteredOutlets.length === 0 ? (
              <div className="p-8 text-center text-sm text-[#6E6E73]">
                No outlets match &ldquo;{search}&rdquo;.
              </div>
            ) : (
              filteredOutlets.map((outlet) => {
                const isSelected = selectedOutlet?.outlet_id === outlet.outlet_id;
                return (
                  <button
                    key={outlet.outlet_id}
                    type="button"
                    onClick={() => setSelectedOutletId(outlet.outlet_id)}
                    className={`w-full px-4 py-3.5 text-left transition-colors duration-150 ease-apple ${
                      isSelected
                        ? 'bg-blue-50/70 ring-1 ring-inset ring-[#0071E3]/25'
                        : 'hover:bg-[#F5F5F7]/70'
                    }`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-start gap-2.5">
                        <span
                          className={`mt-0.5 inline-flex h-6 w-7 shrink-0 items-center justify-center rounded-lg text-xs font-semibold tabular-nums ${
                            isSelected
                              ? 'bg-[#0071E3] text-white'
                              : 'bg-[#F5F5F7] text-[#1D1D1F]'
                          }`}
                        >
                          #{outlet.priority_rank}
                        </span>
                        <div>
                          <div className="text-[14px] font-semibold text-[#1D1D1F]">
                            {outlet.name}
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-[#6E6E73]">
                            <span className="capitalize">{outlet.channel}</span>
                            <span>·</span>
                            <span>{outlet.area}</span>
                            <span>·</span>
                            <span className="font-mono text-[11px] text-[#86868B]">
                              {outlet.outlet_id}
                            </span>
                          </div>
                        </div>
                      </div>
                      <div className="text-right text-xs tabular-nums">
                        <div className="font-semibold text-[#1D1D1F]">
                          {outlet.days_since_last_order}d ago
                        </div>
                        {outlet.last_order_drop_pct > 0 && (
                          <div className="text-[11px] font-medium text-rose-600">
                            -{outlet.last_order_drop_pct}%
                          </div>
                        )}
                      </div>
                    </div>

                    <div className="mt-2.5 flex flex-wrap gap-1.5 pl-9">
                      {outlet.reason_tags.map((tag) => (
                        <span
                          key={tag}
                          className={`inline-flex items-center rounded-md px-2 py-0.5 text-[10px] font-medium ring-1 ${
                            REASON_BADGE_STYLES[tag] ??
                            'bg-slate-50 text-slate-700 ring-slate-200'
                          }`}
                        >
                          {humanizeTag(tag)}
                        </span>
                      ))}
                    </div>
                  </button>
                );
              })
            )}
          </div>
        </section>

        {/* Detail: Outlet Pitch + Order Capture */}
        <section className="space-y-5 lg:col-span-7 xl:col-span-8">
          {selectedOutlet ? (
            <>
              {/* Outlet Detail Card */}
              <div className="apple-card p-6">
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="inline-flex items-center rounded-lg bg-[#0071E3] px-2.5 py-0.5 text-xs font-semibold text-white tabular-nums">
                        Rank #{selectedOutlet.priority_rank}
                      </span>
                      <span className="rounded-md bg-[#F5F5F7] px-2 py-0.5 font-mono text-xs text-[#6E6E73]">
                        {selectedOutlet.outlet_id}
                      </span>
                      <span className="rounded-md bg-[#F5F5F7] px-2 py-0.5 text-xs font-medium capitalize text-[#1D1D1F]">
                        {selectedOutlet.channel}
                      </span>
                    </div>
                    <h2 className="mt-2 text-2xl font-semibold tracking-tight text-[#1D1D1F]">
                      {selectedOutlet.name}
                    </h2>
                    <p className="mt-0.5 text-sm text-[#6E6E73]">
                      {selectedOutlet.area}, {selectedOutlet.region}
                    </p>
                  </div>

                  <div className="grid grid-cols-3 gap-3 text-center">
                    <div className="apple-subcard px-3.5 py-2.5">
                      <div className="text-[11px] font-medium text-[#86868B]">Score</div>
                      <div className="mt-0.5 text-base font-semibold text-[#1D1D1F] tabular-nums">
                        {selectedOutlet.priority_score}
                      </div>
                    </div>
                    <div className="apple-subcard px-3.5 py-2.5">
                      <div className="text-[11px] font-medium text-[#86868B]">Last Order</div>
                      <div className="mt-0.5 text-base font-semibold text-[#1D1D1F] tabular-nums">
                        {selectedOutlet.days_since_last_order}d
                      </div>
                    </div>
                    <div className="apple-subcard px-3.5 py-2.5">
                      <div className="text-[11px] font-medium text-[#86868B]">Order Drop</div>
                      <div className="mt-0.5 flex items-center justify-center gap-1 text-base font-semibold text-rose-600 tabular-nums">
                        <TrendingDown className="h-3.5 w-3.5" />
                        <span>{selectedOutlet.last_order_drop_pct}%</span>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Recommended SKUs */}
                <div className="mt-6">
                  <div className="mb-3 flex items-center justify-between">
                    <h3 className="text-sm font-semibold text-[#1D1D1F]">
                      Recommended SKUs &amp; Pitch Signals
                    </h3>
                    <span className="text-xs text-[#86868B]">
                      Filtered to in-stock depot inventory
                    </span>
                  </div>

                  <div className="space-y-3">
                    {selectedOutlet.recommended_skus.map((sku) => {
                      const isChosen = activeSku?.sku_id === sku.sku_id;
                      return (
                        <div
                          key={sku.sku_id}
                          onClick={() => {
                            setSelectedSkuId(sku.sku_id);
                            setOrderQty(sku.suggested_qty);
                            setLastReceipt(null);
                          }}
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === 'Enter' || e.key === ' ') {
                              e.preventDefault();
                              setSelectedSkuId(sku.sku_id);
                              setOrderQty(sku.suggested_qty);
                              setLastReceipt(null);
                            }
                          }}
                          className={`cursor-pointer rounded-2xl border p-4 transition-all duration-150 ease-apple ${
                            isChosen
                              ? 'border-[#0071E3] bg-blue-50/35 ring-1 ring-[#0071E3]/25'
                              : 'border-black/[0.08] bg-[#FBFBFD] hover:border-black/20'
                          }`}
                        >
                          <div className="flex flex-wrap items-start justify-between gap-2">
                            <div>
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="text-[15px] font-semibold text-[#1D1D1F]">
                                  {sku.sku_name}
                                </span>
                                <span className="rounded bg-black/[0.05] px-1.5 py-0.5 font-mono text-[11px] text-[#6E6E73]">
                                  {sku.sku_id}
                                </span>
                              </div>
                              <div className="mt-1.5 flex flex-wrap items-center gap-2">
                                <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 ring-1 ring-indigo-200/70">
                                  <Sparkles className="h-3 w-3" />
                                  {PITCH_SIGNAL_LABELS[sku.pitch_signal] ??
                                    humanizeTag(sku.pitch_signal)}
                                </span>
                                <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-emerald-200/70 tabular-nums">
                                  <PackageCheck className="h-3 w-3" />
                                  {formatNumber(sku.in_stock_qty)} cases in stock
                                </span>
                              </div>
                            </div>

                            <div className="text-right">
                              <div className="text-[11px] font-medium text-[#86868B]">
                                Suggested Pitch Qty
                              </div>
                              <div className="text-lg font-semibold text-[#0071E3] tabular-nums">
                                {sku.suggested_qty} cases
                              </div>
                            </div>
                          </div>

                          {/* Why Pitched */}
                          <div className="mt-3 rounded-xl bg-white px-3.5 py-2.5 text-xs leading-relaxed text-[#1D1D1F] ring-1 ring-black/[0.06]">
                            <span className="font-semibold text-[#6E6E73]">Why pitched: </span>
                            {sku.pitch_reason}
                          </div>

                          {/* Scheme Summary */}
                          {sku.scheme_summary ? (
                            <div className="mt-2.5 flex items-start gap-2 rounded-xl bg-blue-50/70 px-3.5 py-2 text-xs text-[#0071E3] ring-1 ring-blue-200/70">
                              <Tag className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                              <div>
                                <span className="font-semibold">{sku.scheme_id}: </span>
                                <span>{sku.scheme_summary}</span>
                              </div>
                            </div>
                          ) : (
                            <div className="mt-2.5 text-xs text-[#86868B]">
                              No active scheme applies to this SKU/channel.
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                </div>
              </div>

              {/* Order Capture Panel */}
              <div className="apple-card p-6">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#0071E3]/10 text-[#0071E3]">
                      <ShoppingBag className="h-4 w-4" />
                    </div>
                    <div>
                      <h3 className="text-base font-semibold text-[#1D1D1F]">
                        Order Capture
                      </h3>
                      <p className="text-xs text-[#6E6E73]">
                        Deterministic slab engine + <span className="font-mono">client_order_id</span>{' '}
                        idempotency
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 rounded-xl bg-[#F5F5F7] px-3 py-1.5">
                    <span className="text-[11px] font-medium text-[#6E6E73]">
                      client_order_id:
                    </span>
                    <code className="font-mono text-xs font-medium text-[#1D1D1F]">
                      {clientOrderId}
                    </code>
                    <button
                      type="button"
                      onClick={() => {
                        setClientOrderId(generateClientOrderId());
                        setLastReceipt(null);
                      }}
                      title="Generate new idempotency key"
                      className="rounded-md p-1 text-[#6E6E73] hover:bg-black/[0.06] hover:text-[#1D1D1F]"
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <div className="mt-5 grid grid-cols-1 gap-4 sm:grid-cols-12">
                  <div className="sm:col-span-7">
                    <label
                      htmlFor="order-sku-select"
                      className="block text-xs font-medium text-[#6E6E73]"
                    >
                      Selected SKU
                    </label>
                    <select
                      id="order-sku-select"
                      value={activeSku?.sku_id ?? ''}
                      onChange={(e) => {
                        const found = selectedOutlet.recommended_skus.find(
                          (s) => s.sku_id === e.target.value
                        );
                        setSelectedSkuId(e.target.value);
                        if (found) setOrderQty(found.suggested_qty);
                        setLastReceipt(null);
                      }}
                      className="mt-1.5 min-h-[42px] w-full rounded-xl border border-black/[0.1] bg-white px-3 text-sm font-medium text-[#1D1D1F]"
                    >
                      {selectedOutlet.recommended_skus.map((sku) => (
                        <option key={sku.sku_id} value={sku.sku_id}>
                          {sku.sku_name} ({sku.sku_id})
                        </option>
                      ))}
                    </select>
                  </div>

                  <div className="sm:col-span-5">
                    <label
                      htmlFor="order-qty-input"
                      className="block text-xs font-medium text-[#6E6E73]"
                    >
                      Quantity (Cases)
                    </label>
                    <div className="mt-1.5 flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => setOrderQty((q) => Math.max(1, q - 1))}
                        className="flex h-[42px] w-10 items-center justify-center rounded-xl border border-black/[0.1] bg-[#F5F5F7] text-base font-medium text-[#1D1D1F] hover:bg-black/[0.08]"
                        aria-label="Decrease quantity"
                      >
                        −
                      </button>
                      <input
                        id="order-qty-input"
                        type="number"
                        min={1}
                        max={500}
                        value={orderQty}
                        onChange={(e) =>
                          setOrderQty(Math.max(1, parseInt(e.target.value || '1', 10)))
                        }
                        className="h-[42px] w-full rounded-xl border border-black/[0.1] bg-white px-3 text-center text-sm font-semibold text-[#1D1D1F] tabular-nums"
                      />
                      <button
                        type="button"
                        onClick={() => setOrderQty((q) => q + 1)}
                        className="flex h-[42px] w-10 items-center justify-center rounded-xl border border-black/[0.1] bg-[#F5F5F7] text-base font-medium text-[#1D1D1F] hover:bg-black/[0.08]"
                        aria-label="Increase quantity"
                      >
                        +
                      </button>
                    </div>
                  </div>
                </div>

                {/* Quick presets + Live Slab Feedback */}
                <div className="mt-3 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="text-xs text-[#86868B]">Quick qty:</span>
                    {[5, 10, 15, 25, 50].map((preset) => (
                      <button
                        key={preset}
                        type="button"
                        onClick={() => setOrderQty(preset)}
                        className={`rounded-lg px-2.5 py-1 text-xs font-medium tabular-nums transition-colors ${
                          orderQty === preset
                            ? 'bg-[#1D1D1F] text-white'
                            : 'bg-[#F5F5F7] text-[#6E6E73] hover:bg-black/[0.08] hover:text-[#1D1D1F]'
                        }`}
                      >
                        {preset}
                      </button>
                    ))}
                  </div>

                  <div className="text-xs font-medium text-[#0071E3]">
                    {estimateSlabHint(activeSku, orderQty)}
                  </div>
                </div>

                {/* Submit / Replay Actions */}
                <div className="mt-5 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    disabled={orderMutation.isPending || !activeSku}
                    onClick={() => handlePlaceOrder()}
                    className="inline-flex min-h-[42px] items-center gap-2 rounded-full bg-[#0071E3] px-5 py-2 text-sm font-medium text-white shadow-sm transition-all duration-150 ease-apple hover:bg-[#0077ED] disabled:opacity-50"
                  >
                    <Database className="h-4 w-4" />
                    <span>
                      {orderMutation.isPending
                        ? 'Submitting Order...'
                        : `Place Order (${orderQty} cases)`}
                    </span>
                  </button>

                  {lastReceipt && (
                    <button
                      type="button"
                      disabled={orderMutation.isPending}
                      onClick={() => handlePlaceOrder(lastReceipt.client_order_id)}
                      className="inline-flex min-h-[42px] items-center gap-2 rounded-full border border-black/[0.12] bg-white px-4 py-2 text-sm font-medium text-[#1D1D1F] transition-colors hover:bg-[#F5F5F7] disabled:opacity-50"
                    >
                      <RefreshCw className="h-3.5 w-3.5 text-[#0071E3]" />
                      <span>Replay Same Order (Idempotency Demo)</span>
                    </button>
                  )}
                </div>

                {orderMutation.isError && (
                  <div className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
                    <span className="font-semibold">
                      {orderMutation.error instanceof ApiError
                        ? orderMutation.error.code
                        : 'ORDER_ERROR'}
                      :{' '}
                    </span>
                    {orderMutation.error instanceof Error
                      ? orderMutation.error.message
                      : 'Failed to place order'}
                  </div>
                )}

                {lastReceipt && (
                  <div className="mt-5 rounded-2xl border border-emerald-200/90 bg-emerald-50/60 p-4 transition-all duration-200 ease-apple">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                        <span className="text-sm font-semibold text-emerald-950">
                          Order {lastReceipt.order_id} · {lastReceipt.status.toUpperCase()}
                        </span>
                      </div>

                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ring-1 ${
                          lastReceipt.idempotent_replay
                            ? 'bg-amber-100 text-amber-900 ring-amber-300'
                            : 'bg-emerald-100 text-emerald-900 ring-emerald-300'
                        }`}
                      >
                        {lastReceipt.idempotent_replay
                          ? 'idempotent_replay: true (Deduplicated!)'
                          : 'idempotent_replay: false (New Order)'}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
                      <div className="rounded-xl bg-white/90 px-3 py-2 ring-1 ring-black/[0.05]">
                        <div className="text-[11px] text-[#6E6E73]">Gross Amount</div>
                        <div className="text-sm font-semibold text-[#1D1D1F] tabular-nums">
                          {formatINR(lastReceipt.gross_amount)}
                        </div>
                      </div>
                      <div className="rounded-xl bg-white/90 px-3 py-2 ring-1 ring-black/[0.05]">
                        <div className="text-[11px] text-[#6E6E73]">Slab Discount</div>
                        <div className="text-sm font-semibold text-emerald-700 tabular-nums">
                          -{formatINR(lastReceipt.discount_amount)}
                        </div>
                      </div>
                      <div className="rounded-xl bg-white/90 px-3 py-2 ring-1 ring-black/[0.05]">
                        <div className="text-[11px] text-[#6E6E73]">Free Cases</div>
                        <div className="text-sm font-semibold text-[#0071E3] tabular-nums">
                          +{lastReceipt.free_qty_awarded}
                        </div>
                      </div>
                      <div className="rounded-xl bg-white/90 px-3 py-2 ring-1 ring-black/[0.05]">
                        <div className="text-[11px] text-[#6E6E73]">Net Payable</div>
                        <div className="text-sm font-bold text-[#1D1D1F] tabular-nums">
                          {formatINR(lastReceipt.net_amount)}
                        </div>
                      </div>
                    </div>

                    <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-emerald-900/80">
                      <span>
                        Applied Scheme:{' '}
                        <code className="font-mono font-semibold">
                          {lastReceipt.applied_scheme_id ?? 'None'}
                        </code>
                      </span>
                      <span>Manager Dashboard rollup updated automatically</span>
                    </div>
                  </div>
                )}
              </div>
            </>
          ) : null}
        </section>
      </div>
    </div>
  );
}
