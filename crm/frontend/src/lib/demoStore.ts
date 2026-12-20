import type {
  Batch,
  BlockLot,
  BlockStatus,
  Buyer,
  BuyerMatch,
  ComponentStatus,
  DashboardSummary,
  EdgeDevice,
  HubEvent,
  HubHealth,
  LaptopDashboard,
  NotificationConfig,
  Order,
  ProductClass,
  ProductLine,
  QualityTest,
  Site,
  WaterDay,
} from "./types";

const STORAGE_KEY = "mineloop_crm_demo_v1";
export const DEMO_CHANGE_EVENT = "mineloop-demo-change";
const DEMO_SITE_ID = "demo-site-001";

export interface CrmDemoState {
  enabled: boolean;
  autoDrift: boolean;
  site: {
    code: string;
    name: string;
    district: string;
    state: string;
  };
  water: {
    gradeA: number;
    gradeB: number;
    gradeC: number;
  };
  tests: {
    passPeriod: number;
    failPeriod: number;
    passAll: number;
    failAll: number;
  };
  lots: Record<BlockStatus, number>;
  ordersInPeriod: number;
  batchesInPeriod: number;
  hubsOnline: number;
  hubsTotal: number;
  hub: {
    deviceName: string;
    online: boolean;
    disconnected: boolean;
    fault: string;
    ack: boolean;
    commissioned: boolean;
    openFaults: string[];
    mega: { online: boolean; grams: number; raw: number; estop: boolean; resetEdge: boolean };
    uno: {
      online: boolean;
      target: "A" | "B" | "C";
      outlet: "A" | "B" | "C";
      adc: number;
      s1: string;
      s2: string;
      grade: string;
      manualNtu: { at: number; ntu: number; batch: string }[];
    };
    pit: {
      online: boolean;
      board: string;
      level: "ok" | "full";
      pump: "on" | "off";
      stop: boolean;
    };
    host: { cpu: number; ram: number; storage: number; temperature: number; uptime: number };
    gsm: { connected: boolean; simReady: boolean; registered: boolean; signal: number; delivered: boolean };
  };
  feed: DashboardSummary["feed"];
  extraBatches: Batch[];
  extraBlocks: BlockLot[];
  extraOrders: Order[];
}

export type DemoPreset = "healthy" | "high_turbidity" | "fault_estop" | "high_output" | "empty";

function nowIso(offsetMin = 0): string {
  return new Date(Date.now() - offsetMin * 60_000).toISOString();
}

export function defaultDemoState(): CrmDemoState {
  const nowSec = Math.floor(Date.now() / 1000);
  return {
    enabled: true,
    autoDrift: true,
    site: {
      code: "ML-01",
      name: "Quarry Washing Plant",
      district: "Plant District",
      state: "Tamil Nadu",
    },
    water: { gradeA: 4200, gradeB: 1850, gradeC: 420 },
    tests: { passPeriod: 11, failPeriod: 1, passAll: 46, failAll: 3 },
    lots: {
      Pressed: 3,
      Curing: 5,
      PendingTest: 2,
      Released: 8,
      Held: 1,
      Dispatched: 6,
    },
    ordersInPeriod: 4,
    batchesInPeriod: 9,
    hubsOnline: 1,
    hubsTotal: 1,
    hub: {
      deviceName: "laptop-hub-01",
      online: true,
      disconnected: false,
      fault: "",
      ack: false,
      commissioned: true,
      openFaults: [],
      mega: { online: true, grams: 1240, raw: 4480, estop: false, resetEdge: false },
      uno: {
        online: true,
        target: "A",
        outlet: "A",
        adc: 215,
        s1: "clear",
        s2: "clear",
        grade: "A",
        manualNtu: [
          { at: nowSec - 1800, ntu: 12.4, batch: "B-101" },
          { at: nowSec - 900, ntu: 16.8, batch: "B-102" },
          { at: nowSec - 240, ntu: 11.2, batch: "B-103" },
        ],
      },
      pit: { online: true, board: "NodeMCU", level: "ok", pump: "on", stop: false },
      host: { cpu: 24.5, ram: 46.2, storage: 54.0, temperature: 45.0, uptime: 14280 },
      gsm: { connected: true, simReady: true, registered: true, signal: 24, delivered: true },
    },
    feed: [
      {
        seq: 104,
        event_type: "water.graded",
        event_time: nowIso(4),
        batch_code: "B-103",
        data: { grade: "A", litres: 320, ntu: 11.2 },
        projection: "applied",
      },
      {
        seq: 103,
        event_type: "batch.completed",
        event_time: nowIso(22),
        batch_code: "B-102",
        data: { cake_kg: 185 },
        projection: "applied",
      },
      {
        seq: 102,
        event_type: "water.graded",
        event_time: nowIso(45),
        batch_code: "B-102",
        data: { grade: "B", litres: 210, ntu: 34.5 },
        projection: "applied",
      },
    ],
    extraBatches: [],
    extraBlocks: [],
    extraOrders: [],
  };
}

let cached: CrmDemoState | null = null;
let driftPhase = 0;

function notify(): void {
  if (typeof window !== "undefined") {
    window.dispatchEvent(new CustomEvent(DEMO_CHANGE_EVENT));
  }
}

export function getDemoState(): CrmDemoState {
  if (cached) return cached;
  if (typeof window === "undefined") return defaultDemoState();
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as Partial<CrmDemoState>;
      const base = defaultDemoState();
      cached = {
        ...base,
        ...parsed,
        site: { ...base.site, ...(parsed.site || {}) },
        water: { ...base.water, ...(parsed.water || {}) },
        tests: { ...base.tests, ...(parsed.tests || {}) },
        lots: { ...base.lots, ...(parsed.lots || {}) },
        hub: {
          ...base.hub,
          ...(parsed.hub || {}),
          mega: { ...base.hub.mega, ...(parsed.hub?.mega || {}) },
          uno: { ...base.hub.uno, ...(parsed.hub?.uno || {}) },
          pit: { ...base.hub.pit, ...(parsed.hub?.pit || {}) },
          host: { ...base.hub.host, ...(parsed.hub?.host || {}) },
          gsm: { ...base.hub.gsm, ...(parsed.hub?.gsm || {}) },
        },
        feed: Array.isArray(parsed.feed) ? parsed.feed : base.feed,
        extraBatches: Array.isArray(parsed.extraBatches) ? parsed.extraBatches : [],
        extraBlocks: Array.isArray(parsed.extraBlocks) ? parsed.extraBlocks : [],
        extraOrders: Array.isArray(parsed.extraOrders) ? parsed.extraOrders : [],
      };
      return cached;
    }
  } catch {
    // ignore corrupted localStorage
  }
  cached = defaultDemoState();
  return cached;
}

export function isDemoEnabled(): boolean {
  // Standalone demo mode: always disconnected from backend.
  return true;
}

export function saveDemoState(next: CrmDemoState): CrmDemoState {
  cached = next;
  if (typeof window !== "undefined") {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    } catch {
      // ignore quota errors
    }
  }
  notify();
  return next;
}

export function updateDemoState(mutator: (draft: CrmDemoState) => void): CrmDemoState {
  const clone: CrmDemoState = JSON.parse(JSON.stringify(getDemoState()));
  mutator(clone);
  return saveDemoState(clone);
}

export function applyDemoPreset(preset: DemoPreset): CrmDemoState {
  const base = defaultDemoState();
  base.enabled = true;
  if (preset === "healthy") {
    return saveDemoState(base);
  }
  if (preset === "high_turbidity") {
    base.water = { gradeA: 1400, gradeB: 1900, gradeC: 2450 };
    base.hub.uno.target = "C";
    base.hub.uno.outlet = "C";
    base.hub.uno.adc = 835;
    base.hub.uno.s1 = "cloudy";
    base.hub.uno.s2 = "cloudy";
    base.hub.uno.grade = "C";
    base.hub.pit.pump = "off";
    base.hub.uno.manualNtu.push({ at: Math.floor(Date.now() / 1000), ntu: 88.4, batch: "B-104" });
    base.feed.unshift({
      seq: 110,
      event_type: "water.graded",
      event_time: nowIso(1),
      batch_code: "B-104",
      data: { grade: "C", litres: 410, ntu: 88.4, failsafe: true },
      projection: "applied",
    });
    return saveDemoState(base);
  }
  if (preset === "fault_estop") {
    base.hub.fault = "Stop input active";
    base.hub.openFaults = ["Stop input active"];
    base.hub.mega.estop = true;
    base.hub.pit.pump = "off";
    base.hub.uno.target = "C";
    base.hub.uno.outlet = "C";
    base.feed.unshift({
      seq: 115,
      event_type: "fault.raised",
      event_time: nowIso(0),
      batch_code: "B-103",
      data: { reason: "Stop input active", routed: "C" },
      projection: "applied",
    });
    return saveDemoState(base);
  }
  if (preset === "high_output") {
    base.water = { gradeA: 12800, gradeB: 5400, gradeC: 620 };
    base.tests = { passPeriod: 28, failPeriod: 1, passAll: 142, failAll: 5 };
    base.lots = { Pressed: 6, Curing: 10, PendingTest: 4, Released: 18, Held: 1, Dispatched: 22 };
    base.ordersInPeriod = 12;
    base.batchesInPeriod = 24;
    base.hub.mega.grams = 2480;
    base.hub.mega.raw = 6960;
    return saveDemoState(base);
  }
  // empty
  base.water = { gradeA: 0, gradeB: 0, gradeC: 0 };
  base.tests = { passPeriod: 0, failPeriod: 0, passAll: 0, failAll: 0 };
  base.lots = { Pressed: 0, Curing: 0, PendingTest: 0, Released: 0, Held: 0, Dispatched: 0 };
  base.ordersInPeriod = 0;
  base.batchesInPeriod = 0;
  base.hubsOnline = 0;
  base.hubsTotal = 0;
  base.feed = [];
  base.hub.uno.manualNtu = [];
  return saveDemoState(base);
}

export function subscribeDemo(fn: () => void): () => void {
  if (typeof window === "undefined") return () => {};
  window.addEventListener(DEMO_CHANGE_EVENT, fn);
  return () => window.removeEventListener(DEMO_CHANGE_EVENT, fn);
}

export function tickDemoDrift(): void {
  driftPhase += 1;
}

// --- Synthetic API builders ---

export function demoSites(): Site[] {
  const s = getDemoState().site;
  return [
    {
      id: DEMO_SITE_ID,
      site_code: s.code,
      name: s.name,
      district: s.district,
      state: s.state,
      active: true,
      created_at: nowIso(60 * 24 * 30),
    },
  ];
}

export function demoDashboard(days = 7): DashboardSummary {
  const st = getDemoState();
  const n = Math.max(1, Math.min(30, days));
  const weights = Array.from({ length: n }, (_, i) => 0.7 + 0.55 * Math.sin((i + 1) * 0.9) + (i / n) * 0.3);
  const wSum = weights.reduce((a, b) => a + b, 0) || 1;
  const weekdayFmt = new Intl.DateTimeFormat("en-US", { weekday: "short" });
  const water_by_day: WaterDay[] = weights.map((w, idx) => {
    const d = new Date(Date.now() - (n - 1 - idx) * 86_400_000);
    const frac = w / wSum;
    return {
      date: d.toISOString().slice(0, 10),
      weekday: weekdayFmt.format(d),
      grade_a_litres: Math.round(st.water.gradeA * frac),
      grade_b_litres: Math.round(st.water.gradeB * frac),
      grade_c_litres: Math.round(st.water.gradeC * frac),
    };
  });

  const pendingCount = Math.min(8, Math.max(0, st.lots.PendingTest));
  const pending_tests = Array.from({ length: pendingCount }, (_, i) => ({
    id: `demo-lot-pending-${i + 1}`,
    lot_code: `${st.site.code}-L${String(101 + i).padStart(3, "0")}`,
    quantity: 120 + i * 20,
    since: nowIso((i + 1) * 95),
  }));

  return {
    days: n,
    water_by_day,
    water_totals: { A: st.water.gradeA, B: st.water.gradeB, C: st.water.gradeC },
    batches_in_period: st.batchesInPeriod + st.extraBatches.length,
    lots_by_status: { ...st.lots },
    tests_in_period: { Pass: st.tests.passPeriod, Fail: st.tests.failPeriod },
    tests_all_time: { Pass: st.tests.passAll, Fail: st.tests.failAll },
    orders_in_period: st.ordersInPeriod + st.extraOrders.length,
    pending_tests,
    hubs_total: st.hubsTotal,
    hubs_online: Math.min(st.hubsOnline, st.hubsTotal),
    open_fault_events: st.hub.openFaults.length,
    feed: st.feed,
  };
}

export function demoHubHealth(): HubHealth[] {
  const st = getDemoState();
  if (st.hubsTotal === 0) return [];
  const h = st.hub;
  const nowSec = Math.floor(Date.now() / 1000);
  const drift = st.autoDrift ? Math.round(Math.sin(driftPhase / 2) * 18) : 0;
  const grams = Math.max(0, h.mega.grams + drift);
  const raw = h.mega.raw + drift * 2;
  const adc = Math.max(0, Math.min(1023, h.uno.adc + Math.round(drift / 2)));
  const volts = Math.round(((adc * 5) / 1023) * 100) / 100;

  const comp = (
    station: string | null,
    name: string,
    status: ComponentStatus,
    detail: string,
  ) => ({ station, name, status, detail, at: nowSec });

  const components: LaptopDashboard["components"] = [
    comp(null, "Safety interlock", h.fault ? "Fault" : "Healthy", h.fault || "Ready"),
    comp(null, "Hub host", "Healthy", "Hub service responding"),
    comp(null, "CPU", h.host.cpu >= 90 ? "Warning" : "Healthy", `${h.host.cpu}%`),
    comp(null, "RAM", h.host.ram >= 90 ? "Warning" : "Healthy", `${h.host.ram}%`),
    comp(null, "Storage", h.host.storage >= 90 ? "Warning" : "Healthy", `${h.host.storage}%`),
    comp(null, "Temperature", h.host.temperature >= 80 ? "Warning" : "Healthy", `${h.host.temperature} °C`),
    comp(null, "Uptime", "Healthy", `${h.host.uptime} s`),
    comp("Pit", h.pit.board, h.pit.online ? "Healthy" : "Offline", h.pit.online ? "Current report" : "No current frames"),
    comp("Pit", "Level probe", h.pit.online ? (h.pit.level === "full" ? "Warning" : "Healthy") : "Offline", `${h.pit.level}`),
    comp("Pit", "Tactile STOP", h.pit.online ? (h.pit.stop ? "Fault" : "Healthy") : "Offline", h.pit.stop ? "Pressed" : "Released"),
    comp("Pit", "Relay output", h.pit.online ? "Healthy" : "Offline", `Reported ${h.pit.pump}`),
    comp("Mega", "Arduino Mega", h.mega.online ? "Healthy" : "Offline", h.mega.online ? "Current report" : "No current frames"),
    comp("Mega", "HX711", h.mega.online ? "Healthy" : "Offline", `Raw counts · ${raw}`),
    comp("Mega", "E-stop sense", h.mega.online ? (h.mega.estop ? "Fault" : "Healthy") : "Offline", h.mega.estop ? "Open" : "Closed"),
    comp("Mega", "Reset button", h.mega.online ? "Healthy" : "Offline", h.mega.resetEdge ? "Press detected" : "Ready"),
    comp("Uno", "Arduino Uno", h.uno.online ? "Healthy" : "Offline", h.uno.online ? "Current report" : "No current frames"),
    comp("Uno", "Outlet controller", h.uno.online ? "Healthy" : "Offline", `Command ${h.uno.target} · board ${h.uno.outlet}`),
    comp("Uno", "Turbidity sensor", h.uno.online ? "Healthy" : "Offline", `ADC ${adc} · ${volts.toFixed(2)} V`),
    comp("Uno", "Manual reading", "Healthy", h.uno.manualNtu.length ? `${h.uno.manualNtu.at(-1)?.ntu} NTU` : "No samples"),
    comp(null, "GSM modem", h.gsm.connected ? "Healthy" : "Warning", h.gsm.connected ? "COM12 · Responding" : "No AT response"),
    comp(null, "SIM status", h.gsm.simReady ? "Healthy" : "Warning", h.gsm.simReady ? "COM12 · Ready" : "Not ready"),
    comp(null, "Network registration", h.gsm.registered ? "Healthy" : "Warning", h.gsm.registered ? "COM12 · Registered" : "Not registered"),
    comp(null, "Signal strength", h.gsm.signal > 0 ? "Healthy" : "Warning", `COM12 · CSQ ${h.gsm.signal} / 31`),
    comp(null, "SMS delivery", h.gsm.delivered ? "Healthy" : "Warning", h.gsm.delivered ? "Confirmed" : "Unconfirmed"),
  ];

  const samples = Array.from({ length: 16 }, (_, i) => {
    const t = nowSec - (15 - i) * 6;
    const wave = Math.round(Math.sin((i + driftPhase) * 0.6) * 25);
    return {
      at: t,
      raw: raw + wave * 2,
      scale: { delta: raw - 2000 + wave * 2, grams: Math.max(0, grams + wave) },
      CPU: Math.max(5, Math.min(99, Math.round((h.host.cpu + wave / 10) * 10) / 10)),
      RAM: Math.max(10, Math.min(99, Math.round((h.host.ram + wave / 15) * 10) / 10)),
    };
  });

  const dashboard: LaptopDashboard = {
    at: nowSec,
    disconnected: h.disconnected,
    fault: h.fault,
    ack: h.ack,
    resetPending: false,
    commissioned: h.commissioned,
    scanError: "",
    target: h.uno.target,
    outlet: h.uno.online ? h.uno.outlet : null,
    link: h.uno.online,
    components,
    ports: [
      { port: "COM14", description: "Arduino Mega 2560", station: "Mega", status: h.mega.online ? "Receiving" : "Idle" },
      { port: "COM17", description: "Arduino Uno", station: "Uno", status: h.uno.online ? "Receiving" : "Idle" },
      { port: "COM12", description: "USB-Serial GSM", station: "GSM", status: h.gsm.connected ? "Assigned" : "Idle" },
    ],
    mega: {
      link: h.mega.online,
      raw: h.mega.online ? raw : null,
      scale: h.mega.online ? { delta: raw - 2000, grams } : null,
      estop: h.mega.online ? h.mega.estop : null,
      resetEdge: h.mega.online ? h.mega.resetEdge : null,
    },
    pit: {
      board: h.pit.board,
      link: h.pit.online,
      level: h.pit.online ? h.pit.level : null,
      stop: h.pit.online ? h.pit.stop : null,
      pump: h.pit.online ? h.pit.pump : null,
      cmd: h.pit.pump === "on" ? "run" : "stop",
    },
    optical: h.uno.online
      ? { adc, volts, s1: h.uno.s1, s2: h.uno.s2, grade: h.uno.grade }
      : null,
    reported: {
      ...(h.mega.online ? { Mega: nowSec } : {}),
      ...(h.uno.online ? { Uno: nowSec } : {}),
      ...(h.pit.online ? { Pit: nowSec } : {}),
    },
    frames: { Mega: 420 + driftPhase, Uno: 418 + driftPhase, Pit: 419 + driftPhase },
    samples,
    rows: h.uno.manualNtu.map((m) => ({
      time: new Date(m.at * 1000).toLocaleTimeString(),
      entered: m.ntu,
      jar: m.ntu < 20 ? "A" : m.ntu <= 60 ? "B" : "C",
      confirmed: true,
      batch: m.batch,
    })),
    manualNtu: h.uno.manualNtu,
    events: [
      [nowSec - 20, "Status", h.fault ? `Fault: ${h.fault}` : `Outlet ${h.uno.target} · Weight ${grams} g`],
      [nowSec - 120, "Pit", `Level ${h.pit.level} · Pump ${h.pit.pump}`],
      [nowSec - 300, "Startup", "Ready"],
    ],
    signals: [
      [nowSec - 1, "Mega", "RX", `#${420 + driftPhase} raw ${raw}, stop ${h.mega.estop ? 1 : 0}, reset 0`],
      [nowSec - 1, "Uno", "RX", `LINK ${418 + driftPhase} ${h.uno.outlet}`],
      [nowSec - 1, "Pit", "RX", `#${419 + driftPhase} level ${h.pit.level}, relay ${h.pit.pump}, stop ${h.pit.stop ? 1 : 0}`],
    ],
    builds: {
      mega: { status: "Passed", at: nowSec - 600 },
      uno: { status: "Passed", at: nowSec - 600 },
      nodemcu: { status: "Passed", at: nowSec - 600 },
      unopit: { status: "Passed", at: nowSec - 600 },
    },
  };

  return [
    {
      id: "demo-hub-001",
      device_name: h.deviceName,
      active: true,
      online: h.online,
      last_seen_at: nowIso(0),
      agent_version: "1.0",
      status_at: nowIso(0),
      status: {
        mode: h.disconnected ? "usb" : "bench",
        practice: false,
        outbox_pending: 0,
        sms_live: false,
        hub_version: "1.0",
        temperature_c: h.host.temperature,
        disk_free_mb: 18400,
        memory_available_mb: 4096,
        nodes: [
          { node_id: "pit", kind: "pit", board: h.pit.board, link: h.pit.online ? "ok" : "lost" },
          { node_id: "station1", kind: "station1", board: "Arduino Mega", link: h.mega.online ? "ok" : "lost" },
          { node_id: "station2", kind: "station2", board: "Arduino Uno", link: h.uno.online ? "ok" : "lost" },
          { node_id: "modem", kind: "modem", board: "M590 GSM", link: h.gsm.connected ? "ok" : "lost" },
        ],
        dashboard,
        dashboard_received_at: nowIso(0),
      },
      streams: [
        {
          stream_id: "main",
          acked_seq: 104,
          max_seq: 104,
          first_seen_at: nowIso(60 * 12),
          last_event_at: nowIso(1),
        },
      ],
      pending_gaps: 0,
      quarantined_events: 0,
      open_faults: h.openFaults,
    },
  ];
}

export function demoHubEvents(filter?: { type?: string; projection?: string }): HubEvent[] {
  const st = getDemoState();
  let list: HubEvent[] = st.feed.map((f, idx) => ({
    event_id: `demo-ev-${f.seq}-${idx}`,
    seq: f.seq,
    event_type: f.event_type,
    event_time: f.event_time,
    clock_synced: true,
    batch_code: f.batch_code,
    data: f.data,
    projection: (f.projection as HubEvent["projection"]) || "applied",
    projection_error: null,
    received_at: f.event_time,
  }));
  if (filter?.type) {
    list = list.filter((e) => e.event_type.includes(filter.type!));
  }
  if (filter?.projection) {
    list = list.filter((e) => e.projection === filter.projection);
  }
  return list;
}

export function demoProductLines(): ProductLine[] {
  return [
    {
      id: "demo-pl-c",
      site_id: DEMO_SITE_ID,
      code: "C",
      binder_type: "cement",
      name: "OPC Cement Paver Line",
      trial_proof_ref: null,
      active: true,
    },
    {
      id: "demo-pl-g",
      site_id: DEMO_SITE_ID,
      code: "G",
      binder_type: "geopolymer",
      name: "Geopolymer Masonry Line",
      trial_proof_ref: null,
      active: true,
    },
  ];
}

export function demoBatches(): Batch[] {
  const st = getDemoState();
  const baseCount = Math.min(12, Math.max(0, st.batchesInPeriod));
  const generated: Batch[] = Array.from({ length: baseCount }, (_, i) => ({
    id: `demo-batch-${i + 1}`,
    site_id: DEMO_SITE_ID,
    batch_code: `B-${String(100 + baseCount - i)}`,
    intake_at: nowIso((i + 1) * 180),
    flocculation_log: { status: "logged" },
    dewatering_status: i === 0 ? "Dewatering" : "CakeReady",
    cake_ready_at: i === 0 ? null : nowIso((i + 1) * 140),
    evidence_photo_key: null,
    notes: "Sludge dewatering batch",
    created_at: nowIso((i + 1) * 180),
  }));
  return [...st.extraBatches, ...generated];
}

export function demoBlocks(statusFilter?: string): BlockLot[] {
  const st = getDemoState();
  const statuses: BlockStatus[] = ["Released", "PendingTest", "Curing", "Pressed", "Held", "Dispatched"];
  const generated: BlockLot[] = [];
  let seq = 1;
  for (const status of statuses) {
    const count = Math.min(8, Math.max(0, st.lots[status] ?? 0));
    for (let i = 0; i < count; i++) {
      const code = `${st.site.code}-L${String(seq).padStart(3, "0")}`;
      generated.push({
        id: `demo-lot-${status.toLowerCase()}-${i + 1}`,
        site_id: DEMO_SITE_ID,
        lot_code: code,
        batch_id: "demo-batch-1",
        product_line_id: seq % 2 === 0 ? "demo-pl-g" : "demo-pl-c",
        product_class:
          status === "Released" || status === "Dispatched"
            ? (seq % 2 === 0 ? "Masonry_IS2185" : "Paver_IS15658")
            : null,
        quantity: 150 + (seq % 4) * 50,
        press_force_kn: "180",
        avg_mass_kg: "3.4",
        avg_density_kg_m3: "2120",
        curing_log: { grade_b_water: true },
        qr_token: `demo-qr-${code.toLowerCase()}`,
        status,
        created_at: nowIso(seq * 120),
        updated_at: nowIso(seq * 30),
      });
      seq++;
    }
  }
  const all = [...st.extraBlocks, ...generated];
  return statusFilter ? all.filter((b) => b.status === statusFilter) : all;
}

export function demoBuyers(): Buyer[] {
  return [
    {
      id: "demo-buyer-1",
      site_id: DEMO_SITE_ID,
      organization_name: "Regional Infra Builders",
      contact_name: "Site Contact 1",
      delivery_district: getDemoState().site.district,
      sms_phone: "+91XXXXXXXXXX",
      whatsapp_phone: "+91XXXXXXXXXX",
      whatsapp_opt_in: true,
      preferred_product_classes: ["Paver_IS15658", "Masonry_IS2185"],
      active: true,
    },
    {
      id: "demo-buyer-2",
      site_id: DEMO_SITE_ID,
      organization_name: "Civic Works Corp",
      contact_name: "Site Contact 2",
      delivery_district: getDemoState().site.district,
      sms_phone: "+91XXXXXXXXXX",
      whatsapp_phone: null,
      whatsapp_opt_in: false,
      preferred_product_classes: ["Landscaping", "Masonry_IS2185"],
      active: true,
    },
  ];
}

export function demoBuyerMatches(): BuyerMatch[] {
  return demoBuyers().map((buyer, idx) => ({
    buyer,
    match_score: idx === 0 ? 96 : 82,
    reasons: ["Same district", "Preferred product class"],
  }));
}

export function demoOrders(): Order[] {
  const st = getDemoState();
  const count = Math.min(10, Math.max(0, st.ordersInPeriod));
  const generated: Order[] = Array.from({ length: count }, (_, i) => ({
    id: `demo-order-${i + 1}`,
    site_id: DEMO_SITE_ID,
    order_code: `ORD-${String(100 + count - i)}`,
    buyer_id: i % 2 === 0 ? "demo-buyer-1" : "demo-buyer-2",
    dispatch_slip_code: `DSP-${String(200 + i)}`,
    delivery_code: `DLV-${String(500 + i)}`,
    dispatched_at: nowIso((i + 1) * 240),
    whatsapp_status: i % 2 === 0 ? "sent" : "disabled",
    whatsapp_link: null,
    sms_status: "sent",
    block_ids: [`demo-lot-dispatched-${(i % 4) + 1}`],
    notes: "Standard dispatch order",
  }));
  return [...st.extraOrders, ...generated];
}

export function demoEdgeDevices(): EdgeDevice[] {
  const h = getDemoState().hub;
  return [
    {
      id: "demo-hub-001",
      site_id: DEMO_SITE_ID,
      device_name: h.deviceName,
      last_seen_at: nowIso(0),
      active: true,
      created_at: nowIso(60 * 24 * 14),
      agent_version: "1.0",
      status_at: nowIso(0),
    },
  ];
}

export function demoNotificationConfig(): NotificationConfig {
  return {
    id: "demo-notif-1",
    site_id: DEMO_SITE_ID,
    operator_alert_phones: ["+91XXXXXXXXXX"],
    sms_enabled: true,
    whatsapp_mode: "wa_me",
    sms_min_interval_s: 300,
    updated_at: nowIso(60),
  };
}

// --- Interactive Demo Mutators ---

export function demoCreateBatch(payload: { dewatering_status?: string; notes?: string | null }): Batch {
  const batch: Batch = {
    id: `demo-batch-custom-${Date.now()}`,
    site_id: DEMO_SITE_ID,
    batch_code: `B-${Math.floor(110 + Math.random() * 880)}`,
    intake_at: nowIso(0),
    flocculation_log: {},
    dewatering_status: payload.dewatering_status || "Intake",
    cake_ready_at: null,
    evidence_photo_key: null,
    notes: payload.notes ?? null,
    created_at: nowIso(0),
  };
  updateDemoState((d) => {
    d.extraBatches.unshift(batch);
  });
  return batch;
}

export function demoCreateBlock(payload: {
  batch_id: string;
  product_line_id: string;
  quantity: number;
  press_force_kn?: string | null;
}): BlockLot {
  const code = `${getDemoState().site.code}-L${Math.floor(200 + Math.random() * 799)}`;
  const lot: BlockLot = {
    id: `demo-lot-custom-${Date.now()}`,
    site_id: DEMO_SITE_ID,
    lot_code: code,
    batch_id: payload.batch_id,
    product_line_id: payload.product_line_id,
    product_class: null,
    quantity: payload.quantity,
    press_force_kn: payload.press_force_kn ?? null,
    avg_mass_kg: "3.4",
    avg_density_kg_m3: "2100",
    curing_log: {},
    qr_token: `demo-qr-${code.toLowerCase()}`,
    status: "Pressed",
    created_at: nowIso(0),
    updated_at: nowIso(0),
  };
  updateDemoState((d) => {
    d.extraBlocks.unshift(lot);
    d.lots.Pressed += 1;
  });
  return lot;
}

export function demoAdvanceBlock(blockId: string, target: "Curing" | "PendingTest"): BlockLot {
  const found = demoBlocks().find((b) => b.id === blockId) ?? demoBlocks()[0];
  const updated: BlockLot = { ...found, status: target, updated_at: nowIso(0) };
  updateDemoState((d) => {
    const idx = d.extraBlocks.findIndex((b) => b.id === blockId);
    if (idx >= 0) d.extraBlocks[idx] = updated;
    else d.extraBlocks.unshift(updated);
    if (d.lots[found.status] > 0) d.lots[found.status] -= 1;
    d.lots[target] += 1;
  });
  return updated;
}

export function demoRecordQualityTest(payload: {
  block_id: string;
  outcome: "Pass" | "Fail";
  assigned_product_class?: string | null;
  compression_mpa?: string | null;
  moisture_pct?: string | null;
  proof_ref?: string | null;
  notes?: string | null;
}): QualityTest {
  const targetStatus: BlockStatus = payload.outcome === "Pass" ? "Released" : "Held";
  updateDemoState((d) => {
    if (payload.outcome === "Pass") {
      d.tests.passPeriod += 1;
      d.tests.passAll += 1;
    } else {
      d.tests.failPeriod += 1;
      d.tests.failAll += 1;
    }
    if (d.lots.PendingTest > 0) d.lots.PendingTest -= 1;
    d.lots[targetStatus] += 1;
    const idx = d.extraBlocks.findIndex((b) => b.id === payload.block_id);
    if (idx >= 0) {
      d.extraBlocks[idx].status = targetStatus;
      d.extraBlocks[idx].product_class = (payload.assigned_product_class as ProductClass) ?? "Paver_IS15658";
    }
  });
  return {
    id: `demo-qt-${Date.now()}`,
    site_id: DEMO_SITE_ID,
    block_id: payload.block_id,
    tested_at: nowIso(0),
    outcome: payload.outcome,
    assigned_product_class: (payload.assigned_product_class as ProductClass) ?? "Paver_IS15658",
    compression_mpa: payload.compression_mpa ?? "28.5",
    moisture_pct: payload.moisture_pct ?? "4.2",
    lab_certificate_key: null,
    proof_ref: payload.proof_ref ?? null,
    notes: payload.notes ?? null,
  };
}

export function demoCreateOrder(payload: { buyer_id: string; block_ids: string[]; notes?: string | null }): Order {
  const order: Order = {
    id: `demo-order-custom-${Date.now()}`,
    site_id: DEMO_SITE_ID,
    order_code: `ORD-${Math.floor(200 + Math.random() * 799)}`,
    buyer_id: payload.buyer_id,
    dispatch_slip_code: `DSP-${Math.floor(300 + Math.random() * 699)}`,
    delivery_code: `DLV-${Math.floor(600 + Math.random() * 399)}`,
    dispatched_at: nowIso(0),
    whatsapp_status: "sent",
    whatsapp_link: null,
    sms_status: "sent",
    block_ids: payload.block_ids,
    notes: payload.notes ?? null,
  };
  updateDemoState((d) => {
    d.extraOrders.unshift(order);
    d.lots.Released = Math.max(0, d.lots.Released - payload.block_ids.length);
    d.lots.Dispatched += payload.block_ids.length;
  });
  return order;
}

export function demoPublicPassport(qrToken: string) {
  const st = getDemoState();
  const lot =
    demoBlocks().find((b) => b.qr_token === qrToken) ??
    demoBlocks().find((b) => b.status === "Released") ??
    demoBlocks()[0];
  const now = new Date().toISOString();
  return {
    lot_code: lot?.lot_code ?? "ML-01-L101",
    status: lot?.status ?? "Released",
    site_code: st.site.code,
    site_name: st.site.name,
    site_district: st.site.district,
    batch_code: "B-101",
    production_date: now.slice(0, 10),
    product_line_code: "G",
    binder_type: "geopolymer",
    product_line_name: "Geopolymer Block",
    product_class: lot?.product_class ?? "Paver_IS15658",
    quantity: lot?.quantity ?? 120,
    press_force_kn: lot?.press_force_kn ?? "800",
    avg_mass_kg: lot?.avg_mass_kg ?? "3.4",
    avg_density_kg_m3: lot?.avg_density_kg_m3 ?? "2100",
    grade_b_curing_confirmed: true,
    water_recovery: {
      grade_a_litres: String(st.water.gradeA),
      grade_b_litres: String(st.water.gradeB),
      grade_c_litres: String(st.water.gradeC),
      failsafe_events: 0,
      sample_count: 18,
    },
    quality_verification: {
      id: "demo-qt-passport",
      site_id: DEMO_SITE_ID,
      block_id: lot?.id ?? "demo-lot-released-1",
      tested_at: nowIso(120),
      outcome: "Pass" as const,
      assigned_product_class: lot?.product_class ?? "Paver_IS15658",
      compression_mpa: "31.2",
      moisture_pct: "4.1",
      lab_certificate_key: null,
      proof_ref: "DEMO-CERT-001",
      notes: "Sample demo test record",
    },
    co2_estimate: null,
    chain_verified: true,
    chain_errors: [],
    stage_records: [
      {
        seq_no: 1,
        stage: "Pressed" as const,
        recorded_at: nowIso(60 * 24 * 8),
        evidence_photo_key: null,
        payload_json: { press_force_kn: "800" },
        prev_hash: "GENESIS",
        record_hash: "demo-hash-001",
      },
      {
        seq_no: 2,
        stage: "Curing" as const,
        recorded_at: nowIso(60 * 24 * 7),
        evidence_photo_key: null,
        payload_json: { grade_b_water: true },
        prev_hash: "demo-hash-001",
        record_hash: "demo-hash-002",
      },
      {
        seq_no: 3,
        stage: "Released" as const,
        recorded_at: nowIso(120),
        evidence_photo_key: null,
        payload_json: { outcome: "Pass" },
        prev_hash: "demo-hash-002",
        record_hash: "demo-hash-003",
      },
    ],
    delivery_code: "DLV-501",
  };
}
