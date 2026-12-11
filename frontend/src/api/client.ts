import {
  DEFAULT_PERSONAS,
  mockApproveScheme,
  mockAssistantQuery,
  mockGetAdminSchemes,
  mockGetManagerSummary,
  mockHealth,
  mockPlaceOrder,
  mockUploadScheme,
  mockVisitPlan,
} from './mockData';
import type {
  AdminSchemesResponse,
  ApiErrorEnvelope,
  ApproveSchemeResponse,
  AssistantQueryRequest,
  AssistantQueryResponse,
  CreateOrderRequest,
  CreateOrderResponse,
  HealthResponse,
  ManagerSummaryResponse,
  Persona,
  PersonasResponse,
  UploadSchemeRequest,
  UploadSchemeResponse,
  VisitPlanResponse,
} from './types';

export const API_BASE_URL =
  (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/+$/, '') ||
  'http://localhost:8000';

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export class NetworkOfflineError extends Error {
  constructor(message = 'Backend is unreachable') {
    super(message);
    this.name = 'NetworkOfflineError';
  }
}

export interface AuthContext {
  userId: string;
  role: Persona['role'];
  mockMode: boolean;
}

async function requestJson<T>(
  path: string,
  auth: AuthContext,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  const headers: Record<string, string> = {
    'X-Demo-User-Id': auth.userId,
    'X-Demo-Role': auth.role,
    ...(options.body ? { 'Content-Type': 'application/json' } : {}),
  };

  let res: Response;
  try {
    res = await fetch(url, {
      ...options,
      headers: {
        ...headers,
        ...(options.headers as Record<string, string> | undefined),
      },
    });
  } catch (err) {
    throw new NetworkOfflineError(err instanceof Error ? err.message : 'Network error');
  }

  const text = await res.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!res.ok) {
    const env = parsed as ApiErrorEnvelope | null;
    if (env && env.error) {
      throw new ApiError(res.status, env.error.code, env.error.message, env.error.details);
    }
    throw new ApiError(res.status, 'HTTP_ERROR', `Request failed with status ${res.status}`);
  }

  return parsed as T;
}

function throwMockError(err: unknown): never {
  if (err && typeof err === 'object' && 'code' in err && 'message' in err) {
    const e = err as { status?: number; code: string; message: string; details?: Record<string, unknown> };
    throw new ApiError(e.status ?? 400, e.code, e.message, e.details);
  }
  throw err;
}

export const apiClient = {
  async getHealth(mockMode: boolean): Promise<HealthResponse> {
    if (mockMode) return mockHealth();
    try {
      const res = await fetch(`${API_BASE_URL}/api/v1/health`);
      if (!res.ok) {
        throw new ApiError(res.status, 'SERVICE_UNAVAILABLE', 'Health check failed');
      }
      return (await res.json()) as HealthResponse;
    } catch (err) {
      if (err instanceof ApiError) throw err;
      throw new NetworkOfflineError();
    }
  },

  async getPersonas(mockMode: boolean): Promise<PersonasResponse> {
    if (mockMode) return { personas: DEFAULT_PERSONAS };
    try {
      return await requestJson<PersonasResponse>('/api/v1/auth/personas', {
        userId: 'REP_101',
        role: 'rep',
        mockMode: false,
      });
    } catch (err) {
      if (err instanceof NetworkOfflineError) {
        return { personas: DEFAULT_PERSONAS };
      }
      throw err;
    }
  },

  async getVisitPlanToday(auth: AuthContext, limit = 35): Promise<VisitPlanResponse> {
    if (auth.mockMode) {
      try {
        return mockVisitPlan(auth.userId, auth.role);
      } catch (e) {
        throwMockError(e);
      }
    }
    return requestJson<VisitPlanResponse>(`/api/v1/visit-plan/today?limit=${limit}`, auth);
  },

  async queryAssistant(
    auth: AuthContext,
    payload: AssistantQueryRequest
  ): Promise<AssistantQueryResponse> {
    if (auth.mockMode) {
      try {
        return mockAssistantQuery(auth.userId, payload);
      } catch (e) {
        throwMockError(e);
      }
    }
    return requestJson<AssistantQueryResponse>('/api/v1/assistant/query', auth, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async createOrder(auth: AuthContext, payload: CreateOrderRequest): Promise<CreateOrderResponse> {
    if (auth.mockMode) {
      return mockPlaceOrder(payload);
    }
    return requestJson<CreateOrderResponse>('/api/v1/orders', auth, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async getManagerSummary(auth: AuthContext, area = ''): Promise<ManagerSummaryResponse> {
    if (auth.mockMode) {
      try {
        return mockGetManagerSummary(auth.role, area);
      } catch (e) {
        throwMockError(e);
      }
    }
    const qs = area ? `?area=${encodeURIComponent(area)}` : '';
    return requestJson<ManagerSummaryResponse>(`/api/v1/manager/summary${qs}`, auth);
  },

  async getAdminSchemes(auth: AuthContext): Promise<AdminSchemesResponse> {
    if (auth.mockMode) {
      try {
        return { schemes: mockGetAdminSchemes(auth.role) };
      } catch (e) {
        throwMockError(e);
      }
    }
    return requestJson<AdminSchemesResponse>('/api/v1/admin/schemes', auth);
  },

  async uploadScheme(
    auth: AuthContext,
    payload: UploadSchemeRequest
  ): Promise<UploadSchemeResponse> {
    if (auth.mockMode) {
      try {
        return mockUploadScheme(auth.role, payload);
      } catch (e) {
        throwMockError(e);
      }
    }
    return requestJson<UploadSchemeResponse>('/api/v1/admin/schemes/upload', auth, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  },

  async approveScheme(auth: AuthContext, schemeId: string): Promise<ApproveSchemeResponse> {
    if (auth.mockMode) {
      try {
        return mockApproveScheme(auth.role, schemeId);
      } catch (e) {
        throwMockError(e);
      }
    }
    return requestJson<ApproveSchemeResponse>(
      `/api/v1/admin/schemes/${encodeURIComponent(schemeId)}/approve`,
      auth,
      { method: 'POST' }
    );
  },
};
