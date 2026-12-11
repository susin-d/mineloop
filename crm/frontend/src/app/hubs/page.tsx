"use client";

// Site hubs: what each Raspberry Pi hub and its station nodes last reported.
// Read-only by design: the CRM never sends commands to site hardware (D-27).
// Data contract: crm/iot/contract/hub_events.schema.json

import { useCallback, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Radio, RefreshCw, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { crmApi } from "@/lib/api";
import type { HubEvent, HubHealth, NodeLink, Site } from "@/lib/types";

const LINK_STYLE: Record<NodeLink, string> = {
  ok: "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]",
  lost: "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]",
  unknown: "border-[#dad6cc] bg-[#f6f5f1] text-[#5a5f59]",
  disabled: "border-[#dad6cc] bg-white text-[#8a8f88]",
};

const NODE_LABEL: Record<string, string> = {
  pit: "Pit pump node",
  station1: "Station 1 · dewatering",
  station2: "Station 2 · grading",
  modem: "GSM modem",
  backup: "Backup controller",
};

const FILTERS = [
  { key: "", label: "All" },
  { key: "fault", label: "Faults" },
  { key: "water.graded", label: "Grading" },
  { key: "quarantined", label: "Quarantined" },
] as const;

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "never";
}

function summary(e: HubEvent): string {
  const d = e.data;
  switch (e.event_type) {
    case "water.graded":
      return `Grade ${d.grade} · ${d.source}${d.ntu != null ? ` · ${d.ntu} NTU` : ""}${
        d.outlet_confirmed ? "" : " · outlet not confirmed"
      }`;
    case "water.credited":
      return `Grade ${d.grade} · ${d.litres} L`;
    case "fault":
      return `${d.code} on ${d.node} → ${d.response}`;
    case "fault.cleared":
      return `${d.code} cleared by ${d.operator}`;
    case "pump.changed":
      return `Pump ${d.state} (${d.reason})`;
    case "sms.status":
      return `SMS job ${String(d.job_id).slice(0, 8)}… ${d.status}`;
    case "hub.status":
      return `Status report · agent ${d.agent_version}`;
    default:
      return Object.keys(d).length ? JSON.stringify(d).slice(0, 90) : "";
  }
}

export default function HubsPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [hubs, setHubs] = useState<HubHealth[]>([]);
  const [events, setEvents] = useState<HubEvent[]>([]);
  const [filter, setFilter] = useState<string>("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    crmApi
      .listSites()
      .then((list) => {
        setSites(list);
        if (list[0]) setSiteId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Connect API to load sites"));
  }, []);

  const load = useCallback(async () => {
    if (!siteId) return;
    setLoading(true);
    setError(null);
    try {
      const evFilter =
        filter === "quarantined" ? { projection: "quarantined" } : filter ? { type: filter } : {};
      const [h, ev] = await Promise.all([
        crmApi.listHubHealth(siteId),
        crmApi.listHubEvents(siteId, { ...evFilter, limit: 100 }),
      ]);
      setHubs(h);
      setEvents(ev);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load hub status");
    } finally {
      setLoading(false);
    }
  }, [siteId, filter]);

  useEffect(() => {
    load();
    const t = setInterval(load, 30_000);
    return () => clearInterval(t);
  }, [load]);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#181a18]">Site hubs</h1>
            <p className="text-sm text-[#5a5f59]">
              What each site hub and its station nodes last reported. Updates every 30 s.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {sites.length > 0 && (
              <select
                aria-label="Select quarry site"
                value={siteId}
                onChange={(e) => setSiteId(e.target.value)}
                className="min-h-[44px] rounded-lg border border-[#dad6cc] bg-white px-3 text-sm font-semibold"
              >
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.site_code} — {s.name}
                  </option>
                ))}
              </select>
            )}
            <button type="button" onClick={load} className="ml-btn-secondary" disabled={loading}>
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-[#dad6cc] bg-white px-4 py-3 text-sm text-[#3d413c]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#1f5c4d]" />
          <p>
            Read-only. Pumps and water outlets answer only to the hub and the operator on site; the
            CRM cannot start, stop or switch anything. Hub keys are issued in Settings.
          </p>
        </div>

        {error && (
          <div className="rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-4 py-3 text-sm text-[#962f21]">
            {error}
          </div>
        )}

        {hubs.length === 0 && !error && (
          <div className="ml-card p-6 text-sm text-[#5a5f59]">
            No hub has reported yet. Issue a key in Settings, put it in the hub&apos;s{" "}
            <span className="font-mono-code">crm/iot/config/hub.env</span> and run{" "}
            <span className="font-mono-code">python3 -m hub_agent doctor</span> on the Pi.
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
          {hubs.map((h) => {
            const stream = h.streams[0];
            const nodes = h.status.nodes ?? [];
            const behind = stream ? stream.max_seq - stream.acked_seq : 0;
            return (
              <section key={h.id} className="ml-card space-y-4 p-6">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <Radio className="h-5 w-5 text-[#1f5c4d]" />
                    <h2 className="text-base font-bold">{h.device_name}</h2>
                    {h.status.mode && (
                      <span className="rounded border border-[#dad6cc] px-1.5 py-0.5 text-xs uppercase text-[#5a5f59]">
                        {h.status.mode}
                      </span>
                    )}
                  </div>
                  <span
                    className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${
                      h.online ? LINK_STYLE.ok : LINK_STYLE.lost
                    }`}
                  >
                    {h.online ? "Online" : "Offline"} · last contact {when(h.last_seen_at)}
                  </span>
                </div>

                {h.open_faults.length > 0 ? (
                  <div className="flex items-start gap-2 rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-3 py-2 text-sm text-[#962f21]">
                    <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                    <span>
                      Open faults: <span className="font-mono-code">{h.open_faults.join(", ")}</span>
                      . The site went safe by itself; an operator restart clears them.
                    </span>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 text-sm text-[#175438]">
                    <CheckCircle2 className="h-4 w-4" /> No open faults reported.
                  </div>
                )}

                <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {nodes.map((n) => (
                    <li
                      key={n.node_id}
                      className={`rounded-lg border px-3 py-2 text-sm ${LINK_STYLE[n.link]}`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold">{NODE_LABEL[n.kind] ?? n.kind}</span>
                        <span className="text-xs font-semibold uppercase">{n.link}</span>
                      </div>
                      <div className="font-mono-code text-xs opacity-80">
                        {n.board ?? n.node_id}
                        {n.firmware ? ` · ${n.firmware}` : ""}
                      </div>
                    </li>
                  ))}
                  {nodes.length === 0 && (
                    <li className="text-sm text-[#5a5f59]">No status report received yet.</li>
                  )}
                </ul>

                <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-[#3d413c] sm:grid-cols-4">
                  <dt className="text-[#5a5f59]">Agent</dt>
                  <dd className="font-mono-code">{h.agent_version ?? "—"}</dd>
                  <dt className="text-[#5a5f59]">Status report</dt>
                  <dd>{when(h.status_at)}</dd>
                  <dt className="text-[#5a5f59]">Events received</dt>
                  <dd className="font-mono-code">
                    {stream ? `${stream.acked_seq}${behind ? ` (+${behind} after a gap)` : ""}` : "0"}
                  </dd>
                  <dt className="text-[#5a5f59]">Waiting on hub</dt>
                  <dd className="font-mono-code">{h.status.outbox_pending ?? "—"}</dd>
                  <dt className="text-[#5a5f59]">Quarantined</dt>
                  <dd className="font-mono-code">{h.quarantined_events}</dd>
                  <dt className="text-[#5a5f59]">SMS</dt>
                  <dd>{h.status.sms_live ? "live" : "dry run"}</dd>
                </dl>
              </section>
            );
          })}
        </div>

        <section className="ml-card space-y-3 p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-bold">Received events</h2>
            <div className="flex flex-wrap gap-1" role="tablist" aria-label="Event filter">
              {FILTERS.map((f) => (
                <button
                  key={f.key}
                  type="button"
                  role="tab"
                  aria-selected={filter === f.key}
                  onClick={() => setFilter(f.key)}
                  className={`min-h-[36px] rounded-md border px-3 text-xs font-semibold ${
                    filter === f.key
                      ? "border-[#1f5c4d] bg-[#1f5c4d] text-white"
                      : "border-[#dad6cc] bg-white text-[#3d413c]"
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] text-left text-sm">
              <thead className="text-xs text-[#5a5f59]">
                <tr>
                  <th className="py-2 pr-3 font-semibold">Seq</th>
                  <th className="py-2 pr-3 font-semibold">Hub time</th>
                  <th className="py-2 pr-3 font-semibold">Event</th>
                  <th className="py-2 pr-3 font-semibold">Batch</th>
                  <th className="py-2 pr-3 font-semibold">Detail</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#ece9e1]">
                {events.map((e) => (
                  <tr key={e.event_id} className={e.projection === "quarantined" ? "bg-[#fbf3e4]" : ""}>
                    <td className="py-2 pr-3 font-mono-code text-xs">{e.seq}</td>
                    <td className="py-2 pr-3 text-xs">
                      {new Date(e.event_time).toLocaleString()}
                      {!e.clock_synced && (
                        <span className="ml-1 text-[#8a510c]" title="Hub clock was not synchronised">
                          (clock?)
                        </span>
                      )}
                    </td>
                    <td className="py-2 pr-3 font-mono-code text-xs">{e.event_type}</td>
                    <td className="py-2 pr-3 font-mono-code text-xs">{e.batch_code ?? "—"}</td>
                    <td className="py-2 pr-3 text-xs">
                      {e.projection === "quarantined" ? (
                        <span className="text-[#8a510c]">Not used: {e.projection_error}</span>
                      ) : (
                        summary(e)
                      )}
                    </td>
                  </tr>
                ))}
                {events.length === 0 && (
                  <tr>
                    <td colSpan={5} className="py-4 text-center text-sm text-[#5a5f59]">
                      No events for this filter.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>
    </AppShell>
  );
}
