export type UserRole = 'rep' | 'manager' | 'admin';

export interface ApiErrorDetail {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface ApiErrorEnvelope {
  error: ApiErrorDetail;
}

export interface HealthResponse {
  status: string;
  db: string;
  active_schemes: number;
  cache_entries: number;
  timestamp: string;
}

export interface Persona {
  user_id: string;
  name: string;
  role: UserRole;
  territory_id: string;
  region: string;
  beat_size: number;
  preferred_lang: string;
}

export interface PersonasResponse {
  personas: Persona[];
}

export interface RecommendedSku {
  sku_id: string;
  sku_name: string;
  pitch_signal: string;
  pitch_reason: string;
  suggested_qty: number;
  in_stock_qty: number;
  scheme_id: string | null;
  scheme_summary: string | null;
}

export interface VisitOutlet {
  outlet_id: string;
  name: string;
  channel: string;
  region: string;
  area: string;
  priority_rank: number;
  priority_score: number;
  days_since_last_order: number;
  last_order_drop_pct: number;
  reason_tags: string[];
  recommended_skus: RecommendedSku[];
}

export interface VisitPlanResponse {
  plan_date: string;
  rep_id: string;
  territory_id: string;
  beat_total_outlets: number;
  selected_count: number;
  cache_hit: boolean;
  generated_at: string;
  outlets: VisitOutlet[];
}

export interface SchemeSlab {
  slab_id?: string;
  min_qty: number;
  discount_pct: number;
  free_qty: number;
  flat_amount: number;
}

export interface GroundedScheme {
  scheme_id: string;
  title: string;
  benefit_type: string;
  slabs: SchemeSlab[];
  valid_to: string;
  version: number;
  circular_ref: string;
}

export interface AssistantQueryRequest {
  query: string;
  outlet_id: string;
  preferred_lang: 'auto' | 'en' | 'te' | 'hi';
}

export interface AssistantQueryResponse {
  answer: string;
  placeholder_template: string;
  filled_values: Record<string, string | number | boolean | null>;
  detected_lang: string;
  intent: string;
  rls_enforced_rep_id: string;
  grounded_schemes: GroundedScheme[];
  order_diagnostics: Record<string, unknown> | null;
  citations: string[];
  tool_trace: string[];
  cache_hit: boolean;
  fallback_mode: boolean;
  latency_ms: number;
}

export interface OrderItemRequest {
  sku_id: string;
  qty: number;
  applied_scheme_id?: string | null;
}

export interface CreateOrderRequest {
  client_order_id: string;
  outlet_id: string;
  items: OrderItemRequest[];
}

export interface CreateOrderResponse {
  order_id: string;
  client_order_id: string;
  idempotent_replay: boolean;
  status: string;
  gross_amount: number;
  discount_amount: number;
  free_qty_awarded: number;
  net_amount: number;
  applied_scheme_id: string | null;
}

export interface AreaSales {
  area: string;
  sales: number;
  orders: number;
}

export interface RepSales {
  rep_id: string;
  rep_name: string;
  sales: number;
  orders: number;
}

export interface ProductSales {
  sku_id: string;
  sku_name: string;
  sales: number;
  cases: number;
}

export interface ManagerSummaryResponse {
  manager_id: string;
  rls_territory_scope: string[];
  last_refreshed_at: string;
  total_sales: number;
  total_orders: number;
  by_area: AreaSales[];
  by_rep: RepSales[];
  by_product: ProductSales[];
}

export interface AdminScheme {
  scheme_id: string;
  circular_id: string;
  title: string;
  benefit_type: 'percentage' | 'free_goods' | 'flat_amount' | string;
  region: string | null;
  sku_id: string;
  combo_skus?: string[];
  excluded_channels: string[];
  valid_from: string;
  valid_to: string;
  version: number;
  superseded_by?: string | null;
  supersedes_scheme_id?: string | null;
  status: 'draft' | 'active' | 'expired';
  approved_by?: string | null;
  approved_at?: string | null;
  circular_notes?: string | null;
  slabs: SchemeSlab[];
}

export interface AdminSchemesResponse {
  schemes: AdminScheme[];
}

export interface UploadSchemeRequest {
  title: string;
  circular_id: string;
  sku_id: string;
  benefit_type: 'percentage' | 'free_goods' | 'flat_amount';
  region: string;
  excluded_channels: string[];
  valid_from: string;
  valid_to: string;
  supersedes_scheme_id?: string | null;
  slabs: SchemeSlab[];
  circular_notes: string;
}

export interface UploadSchemeResponse {
  scheme_id: string;
  status: string;
  version: number;
}

export interface ApproveSchemeResponse {
  scheme_id: string;
  status: string;
  expired_scheme_id: string | null;
  cache_cleared_keys: number;
}
