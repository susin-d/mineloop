import type {
  Batch,
  BlockLot,
  Buyer,
  BuyerMatch,
  DashboardSummary,
  EdgeDevice,
  HubEvent,
  HubHealth,
  NotificationConfig,
  Order,
  ProductLine,
  PublicPassport,
  QualityTest,
  Site,
} from "./types";
import {
  demoAdvanceBlock,
  demoBatches,
  demoBlocks,
  demoBuyerMatches,
  demoBuyers,
  demoCreateBatch,
  demoCreateBlock,
  demoCreateOrder,
  demoDashboard,
  demoEdgeDevices,
  demoHubEvents,
  demoHubHealth,
  demoNotificationConfig,
  demoOrders,
  demoProductLines,
  demoRecordQualityTest,
  demoSites,
  isDemoEnabled,
} from "./demoStore";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  (process.env.NEXT_PUBLIC_API_PROXY === "1" ? "" : "http://localhost:8000");

function authHeaders(): HeadersInit {
  if (typeof window === "undefined") return {};
  const token = window.localStorage.getItem("mineloop_jwt");
  const devEmail = window.localStorage.getItem("mineloop_dev_email");
  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  } else if (devEmail) {
    headers["X-Dev-User-Email"] = devEmail;
  }
  return headers;
}

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      ...authHeaders(),
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!resp.ok) {
    const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
    throw new Error(errBody.detail || `Request failed (${resp.status})`);
  }
  if (resp.status === 204) return undefined as T;
  return resp.json() as Promise<T>;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  is_org_admin: boolean;
  is_super_admin: boolean;
  memberships: Record<string, string>;
}

export type ManagedUser = Omit<AuthUser, "is_org_admin"> & { active: boolean };

export const crmApi = {
  ask: (message: string) => apiFetch<{ answer: string }>("/api/v1/assistant", {
    method: "POST", body: JSON.stringify({ message }),
  }),
  stt: async (audio: Blob): Promise<{ transcript: string; language?: string | null }> => {
    const resp = await fetch(`${API_BASE}/api/v1/assistant/stt`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": audio.type || "audio/webm",
        ...authHeaders(),
      },
      body: audio,
      cache: "no-store",
    });
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
      throw new Error(errBody.detail || `STT request failed (${resp.status})`);
    }
    return resp.json() as Promise<{ transcript: string; language?: string | null }>;
  },
  tts: async (text: string): Promise<Blob> => {
    const resp = await fetch(`${API_BASE}/api/v1/assistant/tts`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
      },
      body: JSON.stringify({ text }),
      cache: "no-store",
    });
    if (!resp.ok) {
      const errBody = await resp.json().catch(() => ({ detail: resp.statusText }));
      throw new Error(errBody.detail || `TTS request failed (${resp.status})`);
    }
    return resp.blob();
  },
  users: () => apiFetch<ManagedUser[]>("/api/v1/admin/users"),
  changeAccess: (id: string, change: { active: boolean } | { role: string | null }, site?: string) =>
    apiFetch<void>(`/api/v1/admin/users/${id}${site ? "?site_id=" + site : ""}`, {
      method: "PATCH", headers: { "X-Admin-Action": "access" }, body: JSON.stringify(change),
    }),
  createSite: (data: Pick<Site, "site_code" | "name" | "district" | "state">) =>
    apiFetch<Site>("/api/v1/sites", { method: "POST", body: JSON.stringify(data) }),
  // First-party Auth (HttpOnly session cookies)
  signup: (payload: {
    full_name: string;
    email: string;
    password: string;
    role: string;
    site_code?: string;
    site_name?: string;
    district?: string;
    state?: string;
  }) =>
    apiFetch<{ user: AuthUser }>("/api/v1/auth/signup", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  login: (payload: { email: string; password: string }) =>
    apiFetch<{ user: AuthUser }>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  logout: () =>
    apiFetch<{ status: string }>("/api/v1/auth/logout", {
      method: "POST",
    }),
  me: () => apiFetch<{ user: AuthUser }>("/api/v1/auth/me"),

  // Public (zero login)
  getPublicPassport: (qrToken: string) =>
    apiFetch<PublicPassport>(`/api/v1/public/passports/${encodeURIComponent(qrToken)}`),

  // Sites & Config
  listSites: () =>
    isDemoEnabled() ? Promise.resolve(demoSites()) : apiFetch<Site[]>("/api/v1/sites"),
  listProductLines: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoProductLines())
      : apiFetch<ProductLine[]>(`/api/v1/sites/${siteId}/product-lines`),
  listEdgeDevices: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoEdgeDevices())
      : apiFetch<EdgeDevice[]>(`/api/v1/sites/${siteId}/edge-devices`),
  provisionEdgeDevice: (siteId: string, deviceName: string) =>
    apiFetch<{ id: string; device_name: string; raw_api_key: string }>(
      `/api/v1/sites/${siteId}/edge-devices`,
      { method: "POST", body: JSON.stringify({ device_name: deviceName }) }
    ),
  getDashboard: (siteId: string, days = 7) => {
    if (isDemoEnabled()) return Promise.resolve(demoDashboard(days));
    const tz = -new Date().getTimezoneOffset();
    return apiFetch<DashboardSummary>(
      `/api/v1/sites/${siteId}/dashboard?days=${days}&tz_offset_min=${tz}`
    );
  },

  // Site hubs: read-only (the CRM never commands site hardware, D-27)
  listHubHealth: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoHubHealth())
      : apiFetch<HubHealth[]>(`/api/v1/sites/${siteId}/iot/hubs`),
  listHubEvents: (
    siteId: string,
    filter: { type?: string; projection?: string; deviceId?: string; limit?: number } = {}
  ) => {
    if (isDemoEnabled()) return Promise.resolve(demoHubEvents(filter));
    const q = new URLSearchParams();
    if (filter.type) q.set("type", filter.type);
    if (filter.projection) q.set("projection", filter.projection);
    if (filter.deviceId) q.set("device_id", filter.deviceId);
    q.set("limit", String(filter.limit ?? 100));
    return apiFetch<HubEvent[]>(`/api/v1/sites/${siteId}/iot/events?${q.toString()}`);
  },
  getNotificationConfig: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoNotificationConfig())
      : apiFetch<NotificationConfig>(`/api/v1/sites/${siteId}/notification-config`),
  updateNotificationConfig: (
    siteId: string,
    payload: Omit<NotificationConfig, "id" | "site_id" | "updated_at">
  ) =>
    apiFetch<NotificationConfig>(`/api/v1/sites/${siteId}/notification-config`, {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // Presigned evidence uploads
  presignUpload: (
    siteId: string,
    payload: {
      category: "batch_photo" | "curing_photo" | "lab_certificate" | "stage_photo";
      content_type: string;
      content_length: number;
    }
  ) =>
    apiFetch<{ object_key: string; upload_url: string; expires_in: number }>(
      `/api/v1/sites/${siteId}/uploads/presign`,
      { method: "POST", body: JSON.stringify(payload) }
    ),

  // Batches
  listBatches: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoBatches())
      : apiFetch<Batch[]>(`/api/v1/sites/${siteId}/batches`),
  createBatch: (
    siteId: string,
    payload: {
      dewatering_status?: string;
      evidence_photo_key?: string | null;
      notes?: string | null;
    }
  ) =>
    isDemoEnabled()
      ? Promise.resolve(demoCreateBatch(payload))
      : apiFetch<Batch>(`/api/v1/sites/${siteId}/batches`, {
          method: "POST",
          body: JSON.stringify(payload),
        }),

  // Blocks & Release Gate
  listBlocks: (siteId: string, status?: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoBlocks(status))
      : apiFetch<BlockLot[]>(
          `/api/v1/sites/${siteId}/blocks${status ? `?status=${encodeURIComponent(status)}` : ""}`
        ),
  createBlock: (
    siteId: string,
    payload: {
      batch_id: string;
      product_line_id: string;
      quantity: number;
      press_force_kn?: string | null;
      evidence_photo_key?: string | null;
      notes?: string | null;
    }
  ) =>
    isDemoEnabled()
      ? Promise.resolve(demoCreateBlock(payload))
      : apiFetch<BlockLot>(`/api/v1/sites/${siteId}/blocks`, {
          method: "POST",
          body: JSON.stringify(payload),
        }),
  advanceBlock: (
    siteId: string,
    blockId: string,
    payload: {
      target_stage: "Curing" | "PendingTest";
      curing_log?: Record<string, unknown>;
      evidence_photo_key?: string | null;
      notes?: string | null;
    }
  ) =>
    isDemoEnabled()
      ? Promise.resolve(demoAdvanceBlock(blockId, payload.target_stage))
      : apiFetch<BlockLot>(`/api/v1/sites/${siteId}/blocks/${blockId}/advance`, {
          method: "POST",
          body: JSON.stringify(payload),
        }),
  recordQualityTest: (
    siteId: string,
    payload: {
      block_id: string;
      outcome: "Pass" | "Fail";
      assigned_product_class?: string | null;
      compression_mpa?: string | null;
      moisture_pct?: string | null;
      lab_certificate_key?: string | null;
      proof_ref?: string | null;
      notes?: string | null;
    }
  ) =>
    isDemoEnabled()
      ? Promise.resolve(demoRecordQualityTest(payload))
      : apiFetch<QualityTest>(`/api/v1/sites/${siteId}/quality-tests`, {
          method: "POST",
          body: JSON.stringify(payload),
        }),

  // Buyers & Orders
  listBuyers: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoBuyers())
      : apiFetch<Buyer[]>(`/api/v1/sites/${siteId}/buyers`),
  matchBuyers: (siteId: string, blockId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoBuyerMatches())
      : apiFetch<BuyerMatch[]>(
          `/api/v1/sites/${siteId}/buyers/match?block_id=${encodeURIComponent(blockId)}`
        ),
  listOrders: (siteId: string) =>
    isDemoEnabled()
      ? Promise.resolve(demoOrders())
      : apiFetch<Order[]>(`/api/v1/sites/${siteId}/orders`),
  createOrder: (
    siteId: string,
    payload: { buyer_id: string; block_ids: string[]; notes?: string | null }
  ) =>
    isDemoEnabled()
      ? Promise.resolve(demoCreateOrder(payload))
      : apiFetch<Order>(`/api/v1/sites/${siteId}/orders`, {
          method: "POST",
          body: JSON.stringify(payload),
        }),
};
