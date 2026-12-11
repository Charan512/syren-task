import type {
  AdminScheme,
  ApproveSchemeResponse,
  AssistantQueryRequest,
  AssistantQueryResponse,
  CreateOrderRequest,
  CreateOrderResponse,
  HealthResponse,
  ManagerSummaryResponse,
  Persona,
  UploadSchemeRequest,
  UploadSchemeResponse,
  VisitOutlet,
  VisitPlanResponse,
} from './types';

export const DEFAULT_PERSONAS: Persona[] = [
  {
    user_id: 'REP_101',
    name: 'Ravi Kumar',
    role: 'rep',
    territory_id: 'HYD_SOUTH',
    region: 'Telangana',
    beat_size: 165,
    preferred_lang: 'te',
  },
  {
    user_id: 'REP_102',
    name: 'Priya Sharma',
    role: 'rep',
    territory_id: 'VJA_CENTRAL',
    region: 'Andhra Pradesh',
    beat_size: 148,
    preferred_lang: 'te',
  },
  {
    user_id: 'MGR_01',
    name: 'Suresh Reddy',
    role: 'manager',
    territory_id: 'HYD_SOUTH, HYD_EAST',
    region: 'Telangana',
    beat_size: 0,
    preferred_lang: 'en',
  },
  {
    user_id: 'ADM_01',
    name: 'Trade Marketing Admin',
    role: 'admin',
    territory_id: 'ALL_REGIONS',
    region: 'Telangana & AP',
    beat_size: 0,
    preferred_lang: 'en',
  },
];

const MOCK_OUTLETS_REP_101: VisitOutlet[] = [
  {
    outlet_id: 'OUT_1001',
    name: 'Sri Lakshmi Kirana',
    channel: 'kirana',
    region: 'Telangana',
    area: 'Dilsukhnagar',
    priority_rank: 1,
    priority_score: 94.5,
    days_since_last_order: 16,
    last_order_drop_pct: 32.0,
    reason_tags: ['overdue_reorder', 'order_drop', 'active_scheme'],
    recommended_skus: [
      {
        sku_id: 'SKU_COLA_500',
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        pitch_signal: 'bought_before_overdue',
        pitch_reason: 'Usually orders every 10 days; last order 16 days ago + active slab scheme',
        suggested_qty: 25,
        in_stock_qty: 420,
        scheme_id: 'SCH_2026_12_COLA',
        scheme_summary: 'Tiered Slab: 5% off at 10+ cases, 8% off at 25+ cases (valid till Dec 31)',
      },
      {
        sku_id: 'SKU_MANGO_250',
        sku_name: 'FreshFizz Mango 250ml (24-pack)',
        pitch_signal: 'similar_outlet_top_seller',
        pitch_reason: 'Top seller in Dilsukhnagar kiranas (+22% MoM); in stock at Hyderabad depot',
        suggested_qty: 10,
        in_stock_qty: 310,
        scheme_id: 'SCH_2026_12_MANGO',
        scheme_summary: 'December Mango Intro: 4% off at 10+ cases (valid till Dec 31)',
      },
    ],
  },
  {
    outlet_id: 'OUT_1002',
    name: 'Balaji Super Mart & Bakery',
    channel: 'bakery',
    region: 'Telangana',
    area: 'LB Nagar',
    priority_rank: 2,
    priority_score: 91.2,
    days_since_last_order: 14,
    last_order_drop_pct: 18.5,
    reason_tags: ['overdue_reorder', 'active_scheme'],
    recommended_skus: [
      {
        sku_id: 'SKU_LEMON_500',
        sku_name: 'FreshFizz Lemon Zing 500ml (24-pack)',
        pitch_signal: 'bought_before_overdue',
        pitch_reason: 'High bakery impulse SKU; missed regular Tuesday cycle',
        suggested_qty: 15,
        in_stock_qty: 265,
        scheme_id: 'SCH_2026_12_LEMON',
        scheme_summary: 'Flat ₹40/case off on 15+ cases for Bakery & Kirana',
      },
    ],
  },
  {
    outlet_id: 'OUT_1003',
    name: 'Venkateswara General Stores',
    channel: 'kirana',
    region: 'Telangana',
    area: 'Malakpet',
    priority_rank: 3,
    priority_score: 88.4,
    days_since_last_order: 19,
    last_order_drop_pct: 41.0,
    reason_tags: ['order_drop', 'overdue_reorder'],
    recommended_skus: [
      {
        sku_id: 'SKU_COLA_500',
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        pitch_signal: 'bought_before_overdue',
        pitch_reason: 'Order volume dropped 41% last cycle after brief 2-day depot stockout (now replenished)',
        suggested_qty: 25,
        in_stock_qty: 420,
        scheme_id: 'SCH_2026_12_COLA',
        scheme_summary: 'Tiered Slab: 5% off at 10+ cases, 8% off at 25+ cases (valid till Dec 31)',
      },
    ],
  },
  {
    outlet_id: 'OUT_1004',
    name: 'Raju Pan Palace',
    channel: 'pan',
    region: 'Telangana',
    area: 'Dilsukhnagar',
    priority_rank: 4,
    priority_score: 84.0,
    days_since_last_order: 11,
    last_order_drop_pct: 8.0,
    reason_tags: ['overdue_reorder'],
    recommended_skus: [
      {
        sku_id: 'SKU_JEERA_200',
        sku_name: 'FreshFizz Jeera Masala 200ml (30-pack)',
        pitch_signal: 'similar_outlet_top_seller',
        pitch_reason: 'Fast-moving pan counter pack; note pan channel excluded from Cola/Mango slabs',
        suggested_qty: 12,
        in_stock_qty: 540,
        scheme_id: null,
        scheme_summary: null,
      },
    ],
  },
  ...Array.from({ length: 31 }, (_, idx) => {
    const rank = idx + 5;
    const areas = ['Dilsukhnagar', 'LB Nagar', 'Malakpet', 'Kothapet', 'Vanasthalipuram'];
    const channels = ['kirana', 'bakery', 'kirana', 'pan'];
    const area = areas[idx % areas.length];
    const channel = channels[idx % channels.length];
    const drop = idx % 3 === 0 ? 22 + (idx % 15) : 5 + (idx % 12);
    const days = 9 + (idx % 11);
    const tags = ['overdue_reorder'];
    if (drop >= 20) tags.push('order_drop');
    if (channel !== 'pan') tags.push('active_scheme');
    return {
      outlet_id: `OUT_${1000 + rank}`,
      name: `${['Annapurna', 'Sai Baba', 'Srinivasa', 'Gayatri', 'Nava Bharat', 'Metro'][idx % 6]} ${
        channel === 'bakery' ? 'Bakers' : channel === 'pan' ? 'Pan Shop' : 'Kirana'
      } #${rank}`,
      channel,
      region: 'Telangana',
      area,
      priority_rank: rank,
      priority_score: Number((83.2 - idx * 0.9).toFixed(1)),
      days_since_last_order: days,
      last_order_drop_pct: drop,
      reason_tags: tags,
      recommended_skus: [
        {
          sku_id: 'SKU_COLA_500',
          sku_name: 'FreshFizz Cola 500ml (24-pack)',
          pitch_signal: idx % 2 === 0 ? 'bought_before_overdue' : 'active_scheme',
          pitch_reason: `Regular ${days}-day cycle in ${area}; depot stock healthy`,
          suggested_qty: channel === 'pan' ? 8 : 10,
          in_stock_qty: 420,
          scheme_id: channel === 'pan' ? null : 'SCH_2026_12_COLA',
          scheme_summary:
            channel === 'pan'
              ? null
              : 'Tiered Slab: 5% off at 10+ cases, 8% off at 25+ cases (valid till Dec 31)',
        },
      ],
    } satisfies VisitOutlet;
  }),
];

const MOCK_OUTLETS_REP_102: VisitOutlet[] = [
  {
    outlet_id: 'OUT_2001',
    name: 'Krishna Kanth Kirana',
    channel: 'kirana',
    region: 'Andhra Pradesh',
    area: 'Benz Circle',
    priority_rank: 1,
    priority_score: 93.8,
    days_since_last_order: 15,
    last_order_drop_pct: 28.0,
    reason_tags: ['overdue_reorder', 'order_drop', 'active_scheme'],
    recommended_skus: [
      {
        sku_id: 'SKU_COLA_500',
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        pitch_signal: 'bought_before_overdue',
        pitch_reason: 'Vijayawada high-velocity outlet; 15 days overdue',
        suggested_qty: 25,
        in_stock_qty: 380,
        scheme_id: 'SCH_2026_12_COLA',
        scheme_summary: 'Tiered Slab: 5% off at 10+ cases, 8% off at 25+ cases (valid till Dec 31)',
      },
    ],
  },
];

let mockSchemesStore: AdminScheme[] = [
  {
    scheme_id: 'SCH_2026_12_COLA',
    circular_id: 'CIR-DEC-2026-TG-AP',
    title: 'December Cola Tiered Slab',
    benefit_type: 'percentage',
    region: 'Telangana',
    sku_id: 'SKU_COLA_500',
    excluded_channels: ['pan'],
    valid_from: '2026-12-01',
    valid_to: '2026-12-31',
    version: 1,
    status: 'active',
    approved_by: 'ADM_01',
    approved_at: '2026-12-01T07:45:00Z',
    circular_notes: '5% off on 10+ cases, 8% off on 25+ cases for Kirana and Bakery outlets.',
    slabs: [
      { slab_id: 'SLB_1', min_qty: 10, discount_pct: 5.0, free_qty: 0, flat_amount: 0.0 },
      { slab_id: 'SLB_2', min_qty: 25, discount_pct: 8.0, free_qty: 0, flat_amount: 0.0 },
    ],
  },
  {
    scheme_id: 'SCH_2026_12_MANGO',
    circular_id: 'CIR-DEC-2026-TG-AP',
    title: 'December Mango Base Discount',
    benefit_type: 'percentage',
    region: 'Telangana',
    sku_id: 'SKU_MANGO_250',
    excluded_channels: ['pan'],
    valid_from: '2026-12-01',
    valid_to: '2026-12-31',
    version: 1,
    status: 'active',
    approved_by: 'ADM_01',
    approved_at: '2026-12-01T07:45:00Z',
    circular_notes: '4% off on 10+ cases Mango 250ml.',
    slabs: [{ slab_id: 'SLB_3', min_qty: 10, discount_pct: 4.0, free_qty: 0, flat_amount: 0.0 }],
  },
  {
    scheme_id: 'SCH_2026_12_LEMON',
    circular_id: 'CIR-DEC-2026-TG-AP',
    title: 'December Lemon Flat Per-Case Rebate',
    benefit_type: 'flat_amount',
    region: 'Telangana',
    sku_id: 'SKU_LEMON_500',
    excluded_channels: ['pan'],
    valid_from: '2026-12-01',
    valid_to: '2026-12-31',
    version: 1,
    status: 'active',
    approved_by: 'ADM_01',
    approved_at: '2026-12-01T07:45:00Z',
    circular_notes: 'Flat ₹40 off per case on 15+ cases.',
    slabs: [{ slab_id: 'SLB_4', min_qty: 15, discount_pct: 0.0, free_qty: 0, flat_amount: 40.0 }],
  },
  {
    scheme_id: 'SCH_2026_11_FESTIVE',
    circular_id: 'CIR-NOV-2026-TG-AP',
    title: 'November Festive Combo Offer',
    benefit_type: 'percentage',
    region: 'Telangana',
    sku_id: 'SKU_COLA_500',
    excluded_channels: ['pan'],
    valid_from: '2026-11-01',
    valid_to: '2026-11-30',
    version: 1,
    status: 'expired',
    approved_by: 'ADM_01',
    approved_at: '2026-11-01T08:00:00Z',
    circular_notes: 'Expired November festive scheme.',
    slabs: [{ slab_id: 'SLB_0', min_qty: 10, discount_pct: 6.0, free_qty: 0, flat_amount: 0.0 }],
  },
];

let mockManagerSummary: ManagerSummaryResponse = {
  manager_id: 'MGR_01',
  rls_territory_scope: ['HYD_SOUTH', 'HYD_EAST'],
  last_refreshed_at: new Date().toISOString(),
  total_sales: 1482500,
  total_orders: 142,
  by_area: [
    { area: 'Dilsukhnagar', sales: 620000, orders: 58 },
    { area: 'LB Nagar', sales: 462500, orders: 45 },
    { area: 'Malakpet', sales: 245000, orders: 24 },
    { area: 'Uppal (HYD_EAST)', sales: 155000, orders: 15 },
  ],
  by_rep: [
    { rep_id: 'REP_101', rep_name: 'Ravi Kumar', sales: 845000, orders: 79 },
    { rep_id: 'REP_103', rep_name: 'Kiran Goud', sales: 637500, orders: 63 },
  ],
  by_product: [
    { sku_id: 'SKU_COLA_500', sku_name: 'FreshFizz Cola 500ml (24-pack)', sales: 710000, cases: 1520 },
    { sku_id: 'SKU_MANGO_250', sku_name: 'FreshFizz Mango 250ml (24-pack)', sales: 412500, cases: 980 },
    { sku_id: 'SKU_LEMON_500', sku_name: 'FreshFizz Lemon Zing 500ml (24-pack)', sales: 360000, cases: 810 },
  ],
};

const mockOrderLedger = new Map<string, CreateOrderResponse>();

export function mockHealth(): HealthResponse {
  return {
    status: 'ok (mock)',
    db: 'simulated-in-memory',
    active_schemes: mockSchemesStore.filter((s) => s.status === 'active').length,
    cache_entries: 4,
    timestamp: new Date().toISOString(),
  };
}

export function mockVisitPlan(repId: string, role: string): VisitPlanResponse {
  if (role !== 'rep') {
    throw {
      status: 403,
      code: 'FORBIDDEN',
      message: 'Only sales reps have personal daily visit plans',
    };
  }
  const outlets = repId === 'REP_102' ? MOCK_OUTLETS_REP_102 : MOCK_OUTLETS_REP_101;
  return {
    plan_date: '2026-12-11',
    rep_id: repId,
    territory_id: repId === 'REP_102' ? 'VJA_CENTRAL' : 'HYD_SOUTH',
    beat_total_outlets: repId === 'REP_102' ? 148 : 165,
    selected_count: outlets.length,
    cache_hit: true,
    generated_at: '2026-12-11T06:00:00Z',
    outlets,
  };
}

export function mockAssistantQuery(
  repId: string,
  req: AssistantQueryRequest
): AssistantQueryResponse {
  // Simulate PostgreSQL RLS check!
  const ownOutlets = repId === 'REP_102' ? ['OUT_2001'] : MOCK_OUTLETS_REP_101.map((o) => o.outlet_id);
  if (!ownOutlets.includes(req.outlet_id)) {
    throw {
      status: 403,
      code: 'OUTLET_NOT_ACCESSIBLE',
      message: `Access denied by Row-Level Security: outlet ${req.outlet_id} is not assigned to your rep_id (${repId})`,
      details: { outlet_id: req.outlet_id, rep_id: repId },
    };
  }

  const outlet =
    (repId === 'REP_102' ? MOCK_OUTLETS_REP_102 : MOCK_OUTLETS_REP_101).find(
      (o) => o.outlet_id === req.outlet_id
    ) ?? MOCK_OUTLETS_REP_101[0];

  const qLower = req.query.toLowerCase();
  const isOrderDrop =
    qLower.includes('drop') ||
    qLower.includes('why') ||
    qLower.includes('decrease') ||
    qLower.includes('tagg');

  if (isOrderDrop) {
    return {
      answer: `${outlet.name} (${outlet.area}) orders dropped by ${outlet.last_order_drop_pct}% over the last cycle primarily due to a 16-day reorder gap following a temporary depot stockout earlier this month. Stock is now healthy (420 cases), and the December Cola Tiered Slab (5% at 10+ cases, 8% at 25+ cases) is active to recover basket size.`,
      placeholder_template:
        '{outlet_name} ({area}) orders dropped by {drop_pct}% ({days_since_last_order} days since last order). Active recovery scheme: {sku_name} {min_qty}+ cases -> {benefit}.',
      filled_values: {
        outlet_name: outlet.name,
        area: outlet.area,
        drop_pct: outlet.last_order_drop_pct,
        days_since_last_order: outlet.days_since_last_order,
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        min_qty: '10 / 25',
        benefit: '5% / 8% off',
      },
      detected_lang: 'en',
      intent: 'order_drop_analysis',
      rls_enforced_rep_id: repId,
      grounded_schemes: [
        {
          scheme_id: 'SCH_2026_12_COLA',
          title: 'December Cola Tiered Slab',
          benefit_type: 'percentage',
          slabs: [
            { min_qty: 10, discount_pct: 5.0, free_qty: 0, flat_amount: 0.0 },
            { min_qty: 25, discount_pct: 8.0, free_qty: 0, flat_amount: 0.0 },
          ],
          valid_to: '2026-12-31',
          version: 1,
          circular_ref: 'CIR-DEC-2026-TG-AP p.2',
        },
      ],
      order_diagnostics: {
        outlet_id: outlet.outlet_id,
        last_order_drop_pct: outlet.last_order_drop_pct,
        days_since_last_order: outlet.days_since_last_order,
        previous_30d_cases: 38,
        recent_30d_cases: 26,
        recent_depot_stockouts: ['SKU_COLA_500 (resolved Dec 04)'],
        expired_schemes_affecting_outlet: ['SCH_2026_11_FESTIVE (expired Nov 30)'],
      },
      citations: [
        'CIR-DEC-2026-TG-AP p.2: Cola Kirana & Bakery Slab',
        'orders_trend_tool: parameterized 30d window',
      ],
      tool_trace: [
        `rls_lock(${repId})`,
        `get_outlet_order_trend(${outlet.outlet_id})`,
        `check_recent_stockouts(${outlet.outlet_id})`,
        `lookup_active_schemes(${outlet.outlet_id})`,
        'placeholder_fill_verify()',
      ],
      cache_hit: false,
      fallback_mode: false,
      latency_ms: 48,
    };
  }

  const hasTeluguScript = /[\u0C00-\u0C7F]/.test(req.query);
  const hasHindiScript = /[\u0900-\u097F]/.test(req.query);
  const isTenglish = qLower.includes('enti') || qLower.includes('ee ') || qLower.includes('undi');
  const lang =
    req.preferred_lang !== 'auto'
      ? req.preferred_lang
      : hasHindiScript
        ? 'hi'
        : hasTeluguScript || isTenglish
          ? 'te'
          : 'en';

  const activeCola = mockSchemesStore.find((s) => s.scheme_id === 'SCH_2026_12_COLA');
  const activeMangoV2 = mockSchemesStore.find((s) => s.scheme_id === 'SCH_2026_12_MANGO_V2' && s.status === 'active');

  if (lang === 'hi') {
    return {
      answer: `${outlet.name} (${outlet.channel}) के लिए दिसंबर स्कीम: FreshFizz Cola 500ml के 10+ केस पर 5% छूट और 25+ केस पर 8% छूट उपलब्ध है (31 दिसंबर 2026 तक मान्य)।`,
      placeholder_template:
        '{outlet_name} ({channel}) के लिए दिसंबर स्कीम: {sku_name} के {min_qty}+ केस पर {benefit} उपलब्ध है ({valid_to} तक मान्य)।',
      filled_values: {
        outlet_name: outlet.name,
        channel: outlet.channel,
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        min_qty: '10 / 25',
        benefit: '5% / 8% off',
        valid_to: '2026-12-31',
      },
      detected_lang: 'hi',
      intent: 'scheme_lookup',
      rls_enforced_rep_id: repId,
      grounded_schemes: [
        ...(activeCola
          ? [
              {
                scheme_id: activeCola.scheme_id,
                title: activeCola.title,
                benefit_type: activeCola.benefit_type,
                slabs: activeCola.slabs,
                valid_to: activeCola.valid_to,
                version: activeCola.version,
                circular_ref: `${activeCola.circular_id} p.2`,
              },
            ]
          : []),
        ...(activeMangoV2
          ? [
              {
                scheme_id: activeMangoV2.scheme_id,
                title: activeMangoV2.title,
                benefit_type: activeMangoV2.benefit_type,
                slabs: activeMangoV2.slabs,
                valid_to: activeMangoV2.valid_to,
                version: activeMangoV2.version,
                circular_ref: `${activeMangoV2.circular_id} p.1`,
              },
            ]
          : []),
      ],
      order_diagnostics: null,
      citations: ['CIR-DEC-2026-TG-AP p.2: Cola Kirana & Bakery Slab'],
      tool_trace: [
        `rls_lock(${repId})`,
        `lookup_active_schemes(${outlet.outlet_id})`,
        'hybrid_search(active_chunks)',
        'placeholder_fill_verify()',
      ],
      cache_hit: false,
      fallback_mode: false,
      latency_ms: 44,
    };
  }

  if (lang === 'te') {
    return {
      answer: `${outlet.name} (${outlet.channel}) కోసం డిసెంబర్ స్కీమ్: FreshFizz Cola 500ml 10+ కేసులు ఆర్డర్ చేస్తే 5% తగ్గింపు, 25+ కేసులకు 8% తగ్గింపు లభిస్తుంది (2026-12-31 వరకు చెల్లుబాటు అవుతుంది).${
        activeMangoV2 ? ' అలాగే Mid-Month Mango Boost: 10+ కేసులకు 1 కేసు ఫ్రీ!' : ''
      }`,
      placeholder_template:
        '{outlet_name} ({channel}) కోసం డిసెంబర్ స్కీమ్: {sku_name} {min_qty}+ కేసులు ఆర్డర్ చేస్తే {benefit} లభిస్తుంది ({valid_to} వరకు చెల్లుబాటు అవుతుంది).',
      filled_values: {
        outlet_name: outlet.name,
        channel: outlet.channel,
        sku_name: 'FreshFizz Cola 500ml (24-pack)',
        min_qty: '10 / 25',
        benefit: '5% / 8% off',
        valid_to: '2026-12-31',
      },
      detected_lang: 'te',
      intent: 'scheme_lookup',
      rls_enforced_rep_id: repId,
      grounded_schemes: [
        ...(activeCola
          ? [
              {
                scheme_id: activeCola.scheme_id,
                title: activeCola.title,
                benefit_type: activeCola.benefit_type,
                slabs: activeCola.slabs,
                valid_to: activeCola.valid_to,
                version: activeCola.version,
                circular_ref: `${activeCola.circular_id} p.2`,
              },
            ]
          : []),
        ...(activeMangoV2
          ? [
              {
                scheme_id: activeMangoV2.scheme_id,
                title: activeMangoV2.title,
                benefit_type: activeMangoV2.benefit_type,
                slabs: activeMangoV2.slabs,
                valid_to: activeMangoV2.valid_to,
                version: activeMangoV2.version,
                circular_ref: `${activeMangoV2.circular_id} p.1`,
              },
            ]
          : []),
      ],
      order_diagnostics: null,
      citations: ['CIR-DEC-2026-TG-AP p.2: Cola Kirana & Bakery Slab'],
      tool_trace: [
        `rls_lock(${repId})`,
        `lookup_active_schemes(${outlet.outlet_id})`,
        'hybrid_search(active_chunks)',
        'placeholder_fill_verify()',
      ],
      cache_hit: false,
      fallback_mode: false,
      latency_ms: 42,
    };
  }

  return {
    answer: `Active December scheme for ${outlet.name} (${outlet.channel}): FreshFizz Cola 500ml offers 5% off on 10+ cases and 8% off on 25+ cases (valid till 2026-12-31).`,
    placeholder_template:
      'Active December scheme for {outlet_name} ({channel}): {sku_name} offers {benefit} on {min_qty}+ cases (valid till {valid_to}).',
    filled_values: {
      outlet_name: outlet.name,
      channel: outlet.channel,
      sku_name: 'FreshFizz Cola 500ml (24-pack)',
      min_qty: '10 / 25',
      benefit: '5% / 8% off',
      valid_to: '2026-12-31',
    },
    detected_lang: 'en',
    intent: 'scheme_lookup',
    rls_enforced_rep_id: repId,
    grounded_schemes: activeCola
      ? [
          {
            scheme_id: activeCola.scheme_id,
            title: activeCola.title,
            benefit_type: activeCola.benefit_type,
            slabs: activeCola.slabs,
            valid_to: activeCola.valid_to,
            version: activeCola.version,
            circular_ref: `${activeCola.circular_id} p.2`,
          },
        ]
      : [],
    order_diagnostics: null,
    citations: ['CIR-DEC-2026-TG-AP p.2: Cola Kirana & Bakery Slab'],
    tool_trace: [
      `rls_lock(${repId})`,
      `lookup_active_schemes(${outlet.outlet_id})`,
      'hybrid_search(active_chunks)',
      'placeholder_fill_verify()',
    ],
    cache_hit: false,
    fallback_mode: false,
    latency_ms: 36,
  };
}

export function mockPlaceOrder(req: CreateOrderRequest): CreateOrderResponse {
  const existing = mockOrderLedger.get(req.client_order_id);
  if (existing) {
    return { ...existing, idempotent_replay: true };
  }

  const item = req.items[0];
  const unitPrice = item.sku_id.includes('MANGO') ? 420 : item.sku_id.includes('LEMON') ? 440 : 480;
  const gross = item.qty * unitPrice;
  let discount = 0;
  let freeQty = 0;

  if (item.applied_scheme_id === 'SCH_2026_12_COLA') {
    if (item.qty >= 25) discount = Math.round(gross * 0.08);
    else if (item.qty >= 10) discount = Math.round(gross * 0.05);
  } else if (item.applied_scheme_id === 'SCH_2026_12_MANGO_V2') {
    if (item.qty >= 10) freeQty = Math.floor(item.qty / 10);
  } else if (item.applied_scheme_id === 'SCH_2026_12_MANGO') {
    if (item.qty >= 10) discount = Math.round(gross * 0.04);
  } else if (item.applied_scheme_id === 'SCH_2026_12_LEMON') {
    if (item.qty >= 15) discount = item.qty * 40;
  }

  const net = gross - discount;
  const res: CreateOrderResponse = {
    order_id: `ORD_${10051 + mockOrderLedger.size}`,
    client_order_id: req.client_order_id,
    idempotent_replay: false,
    status: 'accepted',
    gross_amount: gross,
    discount_amount: discount,
    free_qty_awarded: freeQty,
    net_amount: net,
    applied_scheme_id: item.applied_scheme_id ?? null,
  };

  mockOrderLedger.set(req.client_order_id, res);

  // Reflect order immediately in Manager Summary mock!
  mockManagerSummary = {
    ...mockManagerSummary,
    last_refreshed_at: new Date().toISOString(),
    total_sales: mockManagerSummary.total_sales + net,
    total_orders: mockManagerSummary.total_orders + 1,
    by_area: mockManagerSummary.by_area.map((a) =>
      a.area === 'Dilsukhnagar' ? { ...a, sales: a.sales + net, orders: a.orders + 1 } : a
    ),
    by_rep: mockManagerSummary.by_rep.map((r) =>
      r.rep_id === 'REP_101' ? { ...r, sales: r.sales + net, orders: r.orders + 1 } : r
    ),
    by_product: mockManagerSummary.by_product.map((p) =>
      p.sku_id === item.sku_id ? { ...p, sales: p.sales + net, cases: p.cases + item.qty } : p
    ),
  };

  return res;
}

export function mockGetManagerSummary(role: string, area?: string): ManagerSummaryResponse {
  if (role !== 'manager' && role !== 'admin') {
    throw {
      status: 403,
      code: 'FORBIDDEN',
      message: 'Manager or Admin role required',
    };
  }
  if (area) {
    const filteredAreas = mockManagerSummary.by_area.filter((a) => a.area === area);
    const totalSales = filteredAreas.reduce((s, a) => s + a.sales, 0);
    const totalOrders = filteredAreas.reduce((s, a) => s + a.orders, 0);
    return {
      ...mockManagerSummary,
      total_sales: totalSales,
      total_orders: totalOrders,
      by_area: filteredAreas,
    };
  }
  return mockManagerSummary;
}

export function mockGetAdminSchemes(role: string): AdminScheme[] {
  if (role !== 'admin') {
    throw {
      status: 403,
      code: 'FORBIDDEN',
      message: 'Admin role required',
    };
  }
  return mockSchemesStore;
}

export function mockUploadScheme(role: string, req: UploadSchemeRequest): UploadSchemeResponse {
  if (role !== 'admin') {
    throw {
      status: 403,
      code: 'FORBIDDEN',
      message: 'Admin role required',
    };
  }
  const baseId = req.supersedes_scheme_id || `SCH_2026_12_${req.sku_id.replace('SKU_', '')}`;
  const version = 2;
  const schemeId = `${baseId}_V${version}`;
  const newScheme: AdminScheme = {
    scheme_id: schemeId,
    circular_id: req.circular_id,
    title: req.title,
    benefit_type: req.benefit_type,
    region: req.region,
    sku_id: req.sku_id,
    excluded_channels: req.excluded_channels,
    valid_from: req.valid_from,
    valid_to: req.valid_to,
    version,
    supersedes_scheme_id: req.supersedes_scheme_id ?? null,
    status: 'draft',
    circular_notes: req.circular_notes,
    slabs: req.slabs,
  };
  mockSchemesStore = [newScheme, ...mockSchemesStore.filter((s) => s.scheme_id !== schemeId)];
  return { scheme_id: schemeId, status: 'draft', version };
}

export function mockApproveScheme(role: string, schemeId: string): ApproveSchemeResponse {
  if (role !== 'admin') {
    throw {
      status: 403,
      code: 'FORBIDDEN',
      message: 'Admin role required',
    };
  }
  const target = mockSchemesStore.find((s) => s.scheme_id === schemeId && s.status === 'draft');
  if (!target) {
    throw {
      status: 404,
      code: 'NOT_FOUND',
      message: 'Draft scheme not found',
    };
  }
  const expiredId = target.supersedes_scheme_id ?? null;
  mockSchemesStore = mockSchemesStore.map((s) => {
    if (s.scheme_id === schemeId) {
      return {
        ...s,
        status: 'active',
        approved_by: 'ADM_01',
        approved_at: new Date().toISOString(),
      };
    }
    if (expiredId && s.scheme_id === expiredId) {
      return {
        ...s,
        status: 'expired',
        superseded_by: schemeId,
      };
    }
    return s;
  });
  return {
    scheme_id: schemeId,
    status: 'active',
    expired_scheme_id: expiredId,
    cache_cleared_keys: 3,
  };
}
