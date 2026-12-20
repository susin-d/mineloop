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
  demoPublicPassport,
  demoRecordQualityTest,
  demoSites,
  isDemoEnabled,
} from "./demoStore";

const DEMO_USER: AuthUser = {
  id: "demo-user-001",
  email: "demo@mineloop.local",
  full_name: "Demo Operator",
  is_org_admin: true,
  is_super_admin: false,
  memberships: { "demo-site-001": "OrgAdmin" },
};

export async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  // Standalone demo mode: frontend is disconnected from the backend.
  void path;
  void init;
  throw new Error("Demo mode: backend is disconnected.");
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
  ask: async (message: string) => ({
    answer: `Demo mode is active (backend disconnected). You asked: "${message}". All KPIs, batches, block lots, and site hub readings shown here are local sample data.`,
  }),
  stt: async (_audio: Blob): Promise<{ transcript: string; language?: string | null }> => {
    void _audio;
    throw new Error("Voice STT is disabled in standalone demo mode.");
  },
  tts: async (_text: string): Promise<Blob> => {
    void _text;
    throw new Error("Voice TTS is disabled in standalone demo mode.");
  },
  users: async (): Promise<ManagedUser[]> => [
    {
      id: DEMO_USER.id,
      email: DEMO_USER.email,
      full_name: DEMO_USER.full_name,
      is_super_admin: false,
      memberships: DEMO_USER.memberships,
      active: true,
    },
  ],
  changeAccess: async (id: string, change: { active: boolean } | { role: string | null }, site?: string): Promise<void> => {
    void id;
    void change;
    void site;
  },
  createSite: async (data: Pick<Site, "site_code" | "name" | "district" | "state">): Promise<Site> => ({
    id: `demo-site-${Date.now()}`,
    site_code: data.site_code,
    name: data.name,
    district: data.district,
    state: data.state,
    active: true,
    created_at: new Date().toISOString(),
  }),
  // Auth bypassed in standalone demo mode
  signup: async (_payload?: Record<string, unknown>) => {
    void _payload;
    return { user: DEMO_USER };
  },
  login: async (_payload?: { email: string; password: string }) => {
    void _payload;
    return { user: DEMO_USER };
  },
  logout: async () => ({ status: "ok" }),
  me: async () => ({ user: DEMO_USER }),

  // Public (zero login)
  getPublicPassport: async (qrToken: string): Promise<PublicPassport> =>
    demoPublicPassport(qrToken),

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
