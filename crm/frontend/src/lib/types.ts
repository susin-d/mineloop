export type BlockStatus =
  | "Pressed"
  | "Curing"
  | "PendingTest"
  | "Released"
  | "Held"
  | "Dispatched";

export type ProductClass = "Landscaping" | "Masonry_IS2185" | "Paver_IS15658";

export interface Site {
  id: string;
  site_code: string;
  name: string;
  district: string;
  state: string;
  active: boolean;
  created_at: string;
}

export interface ProductLine {
  id: string;
  site_id: string;
  code: "C" | "G";
  binder_type: "cement" | "geopolymer";
  name: string;
  trial_proof_ref: string | null;
  active: boolean;
}

export interface Batch {
  id: string;
  site_id: string;
  batch_code: string;
  intake_at: string;
  flocculation_log: Record<string, unknown>;
  dewatering_status: string;
  cake_ready_at: string | null;
  evidence_photo_key: string | null;
  notes: string | null;
  created_at: string;
}

export interface WaterSummary {
  grade_a_litres: string;
  grade_b_litres: string;
  grade_c_litres: string;
  failsafe_events: number;
  sample_count: number;
}

export interface BlockLot {
  id: string;
  site_id: string;
  lot_code: string;
  batch_id: string;
  product_line_id: string;
  product_class: ProductClass | null;
  quantity: number;
  press_force_kn: string | null;
  avg_mass_kg: string | null;
  avg_density_kg_m3: string | null;
  curing_log: Record<string, unknown>;
  qr_token: string;
  status: BlockStatus;
  created_at: string;
  updated_at: string;
}

export interface QualityTest {
  id: string;
  site_id: string;
  block_id: string;
  tested_at: string;
  outcome: "Pass" | "Fail";
  assigned_product_class: ProductClass | null;
  compression_mpa: string | null;
  moisture_pct: string | null;
  lab_certificate_key: string | null;
  proof_ref: string | null;
  notes: string | null;
}

export interface StageRecord {
  seq_no: number;
  stage: BlockStatus;
  recorded_at: string;
  evidence_photo_key: string | null;
  payload_json: Record<string, unknown>;
  prev_hash: string;
  record_hash: string;
}

export interface Buyer {
  id: string;
  site_id: string;
  organization_name: string;
  contact_name: string;
  delivery_district: string;
  sms_phone: string;
  whatsapp_phone: string | null;
  whatsapp_opt_in: boolean;
  preferred_product_classes: ProductClass[];
  active: boolean;
}

export interface BuyerMatch {
  buyer: Buyer;
  match_score: number;
  reasons: string[];
}

export interface Order {
  id: string;
  site_id: string;
  order_code: string;
  buyer_id: string;
  dispatch_slip_code: string;
  delivery_code: string;
  dispatched_at: string;
  whatsapp_status: string;
  whatsapp_link: string | null;
  sms_status: string;
  block_ids: string[];
  notes: string | null;
}

export interface EdgeDevice {
  id: string;
  site_id: string;
  device_name: string;
  last_seen_at: string | null;
  active: boolean;
  created_at: string;
  agent_version?: string | null;
  status_at?: string | null;
}

// --- Site hubs (read-only IoT views, crm/iot contract; D-27, D-37) ---

export type NodeLink = "ok" | "lost" | "unknown" | "disabled";

export interface HubNode {
  node_id: string;
  kind: "pit" | "station1" | "station2" | "modem" | "backup";
  board?: string | null;
  link: NodeLink;
  firmware?: string | null;
}

export interface HubStream {
  stream_id: string;
  acked_seq: number;
  max_seq: number;
  first_seen_at: string;
  last_event_at: string | null;
}

// Read-only copy of the laptop dashboard (D-85).
// Contract: crm/iot/contract/hub_dashboard.schema.json
export type ComponentStatus = "Healthy" | "Warning" | "Offline" | "Fault" | "Unknown";

export interface LaptopDashboard {
  at: number;
  disconnected: boolean;
  fault?: string;
  ack?: boolean;
  resetPending?: boolean;
  commissioned?: boolean;
  scanError?: string;
  target?: string | null;
  outlet?: string | null;
  link?: boolean;
  components: {
    station: string | null;
    name: string;
    status: ComponentStatus;
    detail: string;
    at: number | null;
  }[];
  ports: { port: string; description: string; station: string | null; status: string }[];
  mega: {
    link?: boolean;
    raw?: number | null;
    scale?: { delta?: number | null; grams?: number | null } | null;
    estop?: boolean | null;
    resetEdge?: boolean | null;
  };
  pit: {
    board?: string;
    link?: boolean;
    level?: string | null;
    stop?: boolean | null;
    pump?: string | null;
    cmd?: string | null;
  };
  optical?: {
    adc?: number | null;
    volts?: number | null;
    s1?: string | null;
    s2?: string | null;
    grade?: string | null;
  } | null;
  reported: Record<string, number>;
  frames: Record<string, number>;
  samples: ({ at: number; raw?: number | null; scale?: { delta?: number | null; grams?: number | null } | null } & Record<string, unknown>)[];
  rows: { time?: string; entered?: string | number | null; jar?: string; confirmed?: boolean; batch?: string }[];
  manualNtu: { at: number; ntu: number; batch?: string }[];
  events: [number, string, string][];
  signals: [number, string, string, string][];
  builds: Record<string, { status?: string; at?: number; binary?: string; reason?: string } | null>;
}

export interface HubHealth {
  id: string;
  device_name: string;
  active: boolean;
  online: boolean;
  last_seen_at: string | null;
  agent_version: string | null;
  status_at: string | null;
  status: {
    mode?: string;
    practice?: boolean;
    components?: { name: string; status: string; detail: string; at: number | null }[];
    outbox_pending?: number;
    sms_live?: boolean;
    hub_version?: string | null;
    temperature_c?: number | null;
    disk_free_mb?: number | null;
    memory_available_mb?: number | null;
    undervoltage?: boolean | null;
    maintenance?: boolean | null;
    nodes?: HubNode[];
    dashboard?: LaptopDashboard;
    dashboard_received_at?: string;
  };
  streams: HubStream[];
  pending_gaps: number;
  quarantined_events: number;
  open_faults: string[];
}

export interface HubEvent {
  event_id: string;
  seq: number;
  event_type: string;
  event_time: string;
  clock_synced: boolean;
  batch_code: string | null;
  data: Record<string, unknown>;
  projection: "applied" | "stored" | "quarantined";
  projection_error: string | null;
  received_at: string;
}

export interface NotificationConfig {
  id: string;
  site_id: string;
  operator_alert_phones: string[];
  sms_enabled: boolean;
  whatsapp_mode: "wa_me" | "cloud_api" | "disabled";
  sms_min_interval_s: number;
  updated_at: string;
}

export interface PublicPassport {
  lot_code: string;
  status: BlockStatus;
  site_code: string;
  site_name: string;
  site_district: string;
  batch_code: string;
  production_date: string;
  product_line_code: string;
  binder_type: string;
  product_line_name: string;
  product_class: ProductClass | null;
  quantity: number;
  press_force_kn: string | null;
  avg_mass_kg: string | null;
  avg_density_kg_m3: string | null;
  grade_b_curing_confirmed: boolean;
  water_recovery: WaterSummary;
  quality_verification: QualityTest | null;
  co2_estimate: {
    kg_co2_per_block: string;
    verification_status: "Provisional" | "Verified";
    proof_ref: string | null;
    source_citation: string;
  } | null;
  chain_verified: boolean;
  chain_errors: string[];
  stage_records: StageRecord[];
  delivery_code: string | null;
}

// --- Dashboard summary (GET /sites/{id}/dashboard) ---

export interface WaterDay {
  date: string;
  weekday: string;
  grade_a_litres: number;
  grade_b_litres: number;
  grade_c_litres: number;
}

export interface DashboardSummary {
  days: number;
  water_by_day: WaterDay[];
  water_totals: { A: number; B: number; C: number };
  batches_in_period: number;
  lots_by_status: Record<BlockStatus, number>;
  tests_in_period: { Pass: number; Fail: number };
  tests_all_time: { Pass: number; Fail: number };
  orders_in_period: number;
  pending_tests: { id: string; lot_code: string; quantity: number; since: string }[];
  hubs_total: number;
  hubs_online: number;
  open_fault_events: number;
  feed: {
    seq: number;
    event_type: string;
    event_time: string;
    batch_code: string | null;
    data: Record<string, unknown>;
    projection: string;
  }[];
}
