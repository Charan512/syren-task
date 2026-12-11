import { useQuery } from '@tanstack/react-query';
import {
  AlertCircle,
  BarChart3,
  Clock,
  Filter,
  IndianRupee,
  Lock,
  Package,
  RefreshCw,
  ShoppingCart,
  Users,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { ApiError, apiClient, type AuthContext } from '../api/client';
import type { Persona } from '../api/types';
import { AccessRestrictedCard } from '../components/AccessRestrictedCard';
import { formatINR, formatNumber, formatTimeShort } from '../utils/format';

interface ManagerDashboardViewProps {
  auth: AuthContext;
  personas: Persona[];
  onSwitchPersona: (persona: Persona) => void;
}

export function ManagerDashboardView({
  auth,
  personas,
  onSwitchPersona,
}: ManagerDashboardViewProps) {
  const [selectedArea, setSelectedArea] = useState<string>('');

  const summaryQuery = useQuery({
    queryKey: ['manager-summary', auth.userId, auth.role, auth.mockMode, selectedArea],
    queryFn: () => apiClient.getManagerSummary(auth, selectedArea),
    retry: false,
    refetchOnMount: 'always',
  });

  // Also keep unfiltered area options so filter dropdown doesn't collapse when filtering
  const allAreasQuery = useQuery({
    queryKey: ['manager-summary-areas', auth.userId, auth.role, auth.mockMode],
    queryFn: () => apiClient.getManagerSummary(auth, ''),
    enabled: auth.role === 'manager' || auth.role === 'admin',
    retry: false,
  });

  const areaOptions = useMemo(() => {
    const source = allAreasQuery.data?.by_area ?? summaryQuery.data?.by_area ?? [];
    return source.map((a) => a.area);
  }, [allAreasQuery.data, summaryQuery.data]);

  if (summaryQuery.error instanceof ApiError && summaryQuery.error.status === 403) {
    return (
      <AccessRestrictedCard
        title="Manager Dashboard Requires Manager or Admin Role"
        description="Territory-level sales rollups are protected by RBAC and Apache Superset-style Row-Level Security filters."
        errorCode={summaryQuery.error.code}
        errorMessage={summaryQuery.error.message}
        suggestedPersonas={personas.filter((p) => p.role === 'manager' || p.role === 'admin')}
        onSwitchPersona={onSwitchPersona}
      />
    );
  }

  if (summaryQuery.isLoading) {
    return (
      <div className="space-y-5">
        <div className="apple-card h-20 animate-pulse bg-white/70" />
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="apple-card h-28 animate-pulse bg-white/70" />
          <div className="apple-card h-28 animate-pulse bg-white/70" />
          <div className="apple-card h-28 animate-pulse bg-white/70" />
        </div>
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
          <div className="apple-card h-72 animate-pulse bg-white/70" />
          <div className="apple-card h-72 animate-pulse bg-white/70" />
          <div className="apple-card h-72 animate-pulse bg-white/70" />
        </div>
      </div>
    );
  }

  if (summaryQuery.isError || !summaryQuery.data) {
    const msg =
      summaryQuery.error instanceof Error
        ? summaryQuery.error.message
        : 'Failed to load manager summary';
    return (
      <div className="apple-card mx-auto mt-8 max-w-lg p-6 text-center">
        <AlertCircle className="mx-auto h-8 w-8 text-rose-500" />
        <h3 className="mt-3 text-base font-semibold text-[#1D1D1F]">
          Could not load Manager Dashboard
        </h3>
        <p className="mt-1 text-sm text-[#6E6E73]">{msg}</p>
        <button
          type="button"
          onClick={() => summaryQuery.refetch()}
          className="mt-4 inline-flex min-h-[40px] items-center gap-2 rounded-full bg-[#0071E3] px-4 py-2 text-sm font-medium text-white hover:bg-[#0077ED]"
        >
          <RefreshCw className="h-4 w-4" />
          <span>Retry</span>
        </button>
      </div>
    );
  }

  const data = summaryQuery.data;
  const maxAreaSales = Math.max(1, ...data.by_area.map((a) => a.sales));
  const maxRepSales = Math.max(1, ...data.by_rep.map((r) => r.sales));
  const maxProductSales = Math.max(1, ...data.by_product.map((p) => p.sales));
  const showsVjaHidden = !data.rls_territory_scope.includes('VJA_CENTRAL');

  return (
    <div className="space-y-5">
      {/* Header + Superset RLS Scope Banner */}
      <div className="apple-card flex flex-wrap items-center justify-between gap-4 px-5 py-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-lg font-semibold tracking-tight text-[#1D1D1F]">
              Near-Real-Time Territory Sales
            </h1>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 px-3 py-0.5 text-xs font-medium text-emerald-800 ring-1 ring-emerald-200/80">
              <Lock className="h-3 w-3 text-emerald-600" />
              <span>Superset RLS Scope:</span>
              <code className="font-mono font-semibold">
                {data.rls_territory_scope.join(', ')}
              </code>
            </span>
            {showsVjaHidden && (
              <span className="rounded-full bg-[#F5F5F7] px-2.5 py-0.5 text-[11px] font-medium text-[#6E6E73] ring-1 ring-black/[0.06]">
                VJA_CENTRAL excluded by RLS
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-[#6E6E73]">
            Manager ID <code className="font-mono text-[#1D1D1F]">{data.manager_id}</code> ·
            Mobile orders write through to PostgreSQL rollup immediately
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="flex items-center gap-1.5 rounded-xl border border-black/[0.08] bg-[#F5F5F7] px-2.5 py-1">
            <Filter className="h-3.5 w-3.5 text-[#6E6E73]" />
            <label htmlFor="area-filter" className="sr-only">
              Filter by Area
            </label>
            <select
              id="area-filter"
              value={selectedArea}
              onChange={(e) => setSelectedArea(e.target.value)}
              className="bg-transparent py-1 text-xs font-medium text-[#1D1D1F] focus:outline-none"
            >
              <option value="">All Scoped Areas</option>
              {areaOptions.map((area) => (
                <option key={area} value={area}>
                  {area}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={() => summaryQuery.refetch()}
            disabled={summaryQuery.isFetching}
            className="inline-flex min-h-[36px] items-center gap-1.5 rounded-xl border border-black/[0.1] bg-white px-3 py-1.5 text-xs font-medium text-[#1D1D1F] transition-colors hover:bg-[#F5F5F7]"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 text-[#0071E3] ${
                summaryQuery.isFetching ? 'animate-spin' : ''
              }`}
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="apple-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#6E6E73]">Total Sales</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-blue-50 text-[#0071E3]">
              <IndianRupee className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 text-3xl font-semibold tracking-tight text-[#1D1D1F] tabular-nums">
            {formatINR(data.total_sales)}
          </div>
          <p className="mt-1 text-xs text-[#86868B]">
            Scoped to {data.rls_territory_scope.join(' + ')}
          </p>
        </div>

        <div className="apple-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#6E6E73]">Total Orders</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-50 text-emerald-600">
              <ShoppingCart className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 text-3xl font-semibold tracking-tight text-[#1D1D1F] tabular-nums">
            {formatNumber(data.total_orders)}
          </div>
          <p className="mt-1 text-xs text-[#86868B]">
            Includes live field orders from Visit Plan
          </p>
        </div>

        <div className="apple-card p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-[#6E6E73]">Last Refreshed</span>
            <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-amber-50 text-amber-600">
              <Clock className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 text-2xl font-semibold tracking-tight text-[#1D1D1F] tabular-nums">
            {formatTimeShort(data.last_refreshed_at)}
          </div>
          <p className="mt-1 text-xs text-[#86868B]">
            5–15 min micro-batch + instant mobile write-through
          </p>
        </div>
      </div>

      {/* Horizontal Bar Visualizations */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        {/* Sales by Area */}
        <section className="apple-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-[#0071E3]" />
              <h2 className="text-sm font-semibold text-[#1D1D1F]">Sales by Area</h2>
            </div>
            <span className="text-[11px] text-[#86868B] tabular-nums">
              {data.by_area.length} areas
            </span>
          </div>
          <div className="space-y-4">
            {data.by_area.map((row) => {
              const pct = Math.max(4, Math.round((row.sales / maxAreaSales) * 100));
              return (
                <div key={row.area}>
                  <div className="flex items-baseline justify-between text-xs">
                    <span className="font-medium text-[#1D1D1F]">{row.area}</span>
                    <span className="font-semibold text-[#1D1D1F] tabular-nums">
                      {formatINR(row.sales)}
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#F5F5F7]">
                    <div
                      className="h-full rounded-full bg-[#0071E3] transition-all duration-300 ease-apple"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <div className="mt-1 text-right text-[11px] text-[#86868B] tabular-nums">
                    {formatNumber(row.orders)} orders
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Sales by Rep */}
        <section className="apple-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Users className="h-4 w-4 text-[#0071E3]" />
              <h2 className="text-sm font-semibold text-[#1D1D1F]">Sales by Rep</h2>
            </div>
            <span className="text-[11px] text-[#86868B] tabular-nums">
              {data.by_rep.length} reps
            </span>
          </div>
          <div className="space-y-4">
            {data.by_rep.map((row) => {
              const pct = Math.max(4, Math.round((row.sales / maxRepSales) * 100));
              return (
                <div key={row.rep_id}>
                  <div className="flex items-baseline justify-between text-xs">
                    <div>
                      <span className="font-medium text-[#1D1D1F]">{row.rep_name}</span>{' '}
                      <span className="font-mono text-[10px] text-[#86868B]">
                        {row.rep_id}
                      </span>
                    </div>
                    <span className="font-semibold text-[#1D1D1F] tabular-nums">
                      {formatINR(row.sales)}
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#F5F5F7]">
                    <div
                      className="h-full rounded-full bg-[#1D1D1F] transition-all duration-300 ease-apple"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <div className="mt-1 text-right text-[11px] text-[#86868B] tabular-nums">
                    {formatNumber(row.orders)} orders
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        {/* Sales by Product */}
        <section className="apple-card p-5">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Package className="h-4 w-4 text-[#0071E3]" />
              <h2 className="text-sm font-semibold text-[#1D1D1F]">Sales by Product</h2>
            </div>
            <span className="text-[11px] text-[#86868B] tabular-nums">
              {data.by_product.length} SKUs
            </span>
          </div>
          <div className="space-y-4">
            {data.by_product.map((row) => {
              const pct = Math.max(4, Math.round((row.sales / maxProductSales) * 100));
              return (
                <div key={row.sku_id}>
                  <div className="flex items-baseline justify-between gap-2 text-xs">
                    <span className="truncate font-medium text-[#1D1D1F]">
                      {row.sku_name}
                    </span>
                    <span className="shrink-0 font-semibold text-[#1D1D1F] tabular-nums">
                      {formatINR(row.sales)}
                    </span>
                  </div>
                  <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-[#F5F5F7]">
                    <div
                      className="h-full rounded-full bg-emerald-600 transition-all duration-300 ease-apple"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <div className="mt-1 flex items-center justify-between text-[11px] text-[#86868B] tabular-nums">
                    <span className="font-mono text-[10px]">{row.sku_id}</span>
                    <span>{formatNumber(row.cases)} cases</span>
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </div>
  );
}
