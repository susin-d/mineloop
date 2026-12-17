// Plain-language lines for hub events (contract: crm/iot/contract/hub_events.schema.json).

export interface EventLike {
  event_type: string;
  data: Record<string, unknown>;
  batch_code: string | null;
}

const STOP_REASON: Record<string, string> = {
  level_full: "the level probe reached the line",
  operator: "the operator pressed Stop",
  fill_timeout: "the fill timed out",
};

const NODE: Record<string, string> = {
  pit: "pit node",
  station1: "Station 1",
  station2: "Station 2",
  hub: "hub",
};

export function describeEvent(e: EventLike): string {
  const d = e.data;
  const batch = e.batch_code ? ` (${e.batch_code})` : "";
  switch (e.event_type) {
    case "hub.deployment":
      return [String(d.revision).slice(0, 12), d.component, d.phase, d.reason,
        d.previous && "previous " + String(d.previous).slice(0, 12)].filter(Boolean).join(" · ");
    case "water.graded": {
      const reading =
        d.ntu != null ? `${d.ntu} NTU` : d.over_range ? "over range" : "no reading";
      const src = d.source === "sensor" ? "sensor" : "manual reading";
      return `Water graded ${d.grade} from a ${src} (${reading})${
        d.outlet_confirmed ? "" : ", outlet not confirmed"
      }${batch}.`;
    }
    case "water.credited":
      return `${Number(d.litres).toLocaleString()} L credited to Grade ${d.grade}${batch}.`;
    case "batch.started":
      return `Batch started by ${d.operator}${batch}.`;
    case "batch.dosed":
      return `Flocculant added: ${d.product}${batch}.`;
    case "batch.bag_filled":
      return `Bag filled; dewatering started${batch}.`;
    case "batch.ready":
      return `Cake is ready to press${batch}.`;
    case "batch.closed":
      return `Batch closed (${String(d.end_reason).replace("_", " ")})${batch}.`;
    case "batch.completed":
      return `Batch completed${d.cake_kg != null ? ` (${Number(d.cake_kg).toLocaleString()} kg cake)` : ""}${batch}.`;
    case "weight.sample":
      return `Bag weight ${Number(d.grams).toLocaleString()} g${batch}.`;
    case "pump.changed":
      return d.state === "run"
        ? "Pit pump started."
        : `Pit pump stopped: ${STOP_REASON[String(d.reason)] ?? d.reason}.`;
    case "fault":
      return `Fault ${d.code} on the ${NODE[String(d.node)] ?? d.node}. Site went safe: ${d.response}.`;
    case "fault.cleared":
      return `${d.code} cleared by ${d.operator}.`;
    case "sms.status":
      return `SMS job ${String(d.job_id).slice(0, 8)} ${d.status}.`;
    case "hub.status":
      return `Status report from the hub (agent ${d.agent_version}).`;
    default:
      return `${e.event_type}${batch}`;
  }
}

/** Events a person did on site (shown on the right in the feed). */
export function personOf(e: EventLike): string | null {
  const op = e.data.operator;
  if (typeof op === "string" && op && !op.startsWith("auto")) return op;
  return null;
}

export function isFault(e: EventLike): boolean {
  return e.event_type === "fault";
}
