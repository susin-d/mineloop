"use client";

// Site hubs: what each site hub and its station nodes last reported.
// Read-only by design: the CRM never sends commands to site hardware (D-27).
// Data contracts: crm/iot/contract/hub_events.schema.json and, for the laptop
// dashboard copy shown on every tab (D-85), hub_dashboard.schema.json

import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Radio,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { crmApi } from "@/lib/api";
import { describeEvent } from "@/lib/events";
import { LaptopDashboardView } from "@/components/hubs/LaptopDashboard";
import type { HubEvent, HubHealth, NodeLink, Site } from "@/lib/types";

const LINK_STYLE: Record<NodeLink, string> = {
  ok: "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]",
  lost: "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]",
  unknown: "border-[#ebe8f0] bg-[#f4f2f7] text-[#6b6b78]",
  disabled: "border-[#ebe8f0] bg-white text-[#8e8d9a]",
};

const NODE_LABEL: Record<string, string> = {
  pit: "Pit pump node",
  station1: "Station 1 · dewatering",
  station2: "Station 2 · grading",
  modem: "GSM modem",
  backup: "Backup controller",
};

const pages = [
  "Overview",
  "Station 1",
  "Station 2",
  "Station 3",
  "Signals",
  "Firmware",
  "Health",
  "Activity",
];
const routes = [
  "",
  "mega",
  "uno",
  "pit",
  "signals",
  "firmware",
  "health",
  "activity",
];
const stations = [
  {
    kind: "station1",
    title: "Dewatering",
    event: "weight.sample",
    field: "grams",
    unit: "g",
  },
  {
    kind: "station2",
    title: "Outlet grading",
    event: "water.graded",
    field: "ntu",
    unit: "NTU",
  },
  {
    kind: "pit",
    title: "Pit feed pump",
    event: "pump.changed",
    field: "state",
    unit: "",
  },
];

function Trend({
  events,
  field,
  unit,
}: {
  events: HubEvent[];
  field: string;
  unit: string;
}) {
  const values = events
    .slice()
    .reverse()
    .flatMap((e) => {
      const value = e.data[field];
      return e.projection !== "quarantined" && typeof value === "number"
        ? [{ value, time: e.received_at }]
        : [];
    });
  const max = Math.max(0, ...values.map((v) => v.value));
  const min = Math.min(0, ...values.map((v) => v.value));
  const range = max - min || 1;
  return (
    <section className="ml-card p-5">
      <h2 className="font-bold">
        {field === "grams" ? "Bag weight" : "Turbidity"} · {unit}
      </h2>
      {values.length ? (
        <>
          <p className="text-sm text-gray-600">
            Latest numeric sample · {values.at(-1)?.value} {unit} ·{" "}
            {when(values.at(-1)!.time)}
          </p>
          <div className="mt-5 flex h-28 items-end gap-1 border-b border-gray-200">
            {values.map(({ value, time }, i) => (
              <div
                key={i}
                className="relative h-full max-w-8 flex-1"
                title={when(time) + " · " + value + " " + unit}
              >
                <div
                  className="absolute w-full rounded-sm bg-[#3b6fc4]"
                  style={{
                    bottom: ((Math.min(value, 0) - min) / range) * 100 + "%",
                    height: Math.max(1, (Math.abs(value) / range) * 100) + "%",
                  }}
                />
              </div>
            ))}
          </div>
          <small>Site samples in receipt order · oldest first</small>
        </>
      ) : (
        <p className="text-sm text-gray-600">No numeric samples received.</p>
      )}
    </section>
  );
}

const FILTERS = [
  { key: "", label: "All" },
  { key: "fault", label: "Faults" },
  { key: "water.graded", label: "Grading" },
  { key: "quarantined", label: "Quarantined" },
] as const;

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString() : "never";
}

export default function HubsPage() {
  const [page, setPage] = useState(0);
  const station = stations[page - 1];
  const request = useRef(0);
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
      .catch((err) =>
        setError(
          err instanceof Error ? err.message : "Connect API to load sites",
        ),
      );
  }, []);

  const load = useCallback(async () => {
    const id = ++request.current;
    if (!siteId) return;
    setLoading(true);
    setError(null);
    try {
      const evFilter =
        filter === "quarantined"
          ? { projection: "quarantined" }
          : filter
            ? { type: filter }
            : {};
      const [h, ev] = await Promise.all([
        crmApi.listHubHealth(siteId),
        crmApi.listHubEvents(siteId, { ...evFilter, limit: 100 }),
      ]);
      if (id !== request.current) return;
      setHubs(h);
      setEvents(ev);
    } catch (err) {
      if (id !== request.current) return;
      setError(
        err instanceof Error ? err.message : "Failed to load hub status",
      );
    } finally {
      if (id === request.current) setLoading(false);
    }
  }, [siteId, filter]);

  useEffect(() => {
    load();
    const t = setInterval(load, 10_000);
    return () => clearInterval(t);
  }, [load]);

  const mirrored = hubs.some((h) => h.status.dashboard);

  function selectPage(index: number) {
    const nextFilter = stations[index - 1]?.event ?? "";
    if (filter !== nextFilter) {
      request.current++;
      setEvents([]);
      setFilter(nextFilter);
    }
    setPage(index);
  }

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1b1b22]">Site hubs</h1>
            <p className="text-sm text-[#6b6b78]">
              The laptop dashboard of each site hub, as it last reported.
              Updates every 10 s.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {sites.length > 0 && (
              <select
                aria-label="Select quarry site"
                value={siteId}
                onChange={(e) => {
                  request.current++;
                  setHubs([]);
                  setEvents([]);
                  setSiteId(e.target.value);
                }}
                className="min-h-[44px] rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm font-semibold"
              >
                {sites.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.site_code} — {s.name}
                  </option>
                ))}
              </select>
            )}
            <button
              type="button"
              onClick={load}
              className="ml-btn-secondary"
              disabled={loading}
            >
              <RefreshCw
                className={`h-4 w-4 ${loading ? "animate-spin" : ""}`}
              />
              Refresh
            </button>
          </div>
        </div>

        <div className="flex items-start gap-2 rounded-lg border border-[#ebe8f0] bg-white px-4 py-3 text-sm text-[#3b3b46]">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-[#3b6fc4]" />
          <p>
            Read-only. Pumps and water outlets answer only to the hub and the
            operator on site; the CRM cannot start, stop or switch anything. Hub
            keys are issued in Settings.
          </p>
        </div>

        <nav
          aria-label="Hub dashboard"
          className="flex flex-wrap gap-1 rounded-xl border border-[#ebe8f0] bg-white p-1"
        >
          {pages.map((name, i) => (
            <button
              key={name}
              aria-current={i === page ? "page" : undefined}
              className={`min-h-11 grow rounded-lg px-3 text-sm font-semibold ${i === page ? "bg-[#213555] text-white" : "hover:bg-slate-100"}`}
              onClick={() => {
                if (i !== page) selectPage(i);
              }}
            >
              {name}
            </button>
          ))}
        </nav>
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-xl font-bold">{station?.title ?? pages[page]}</h2>
          <a
            className="ml-btn-secondary"
            target="_blank"
            rel="noreferrer"
            href={`http://127.0.0.1:5000/${routes[page]}`}
          >
            Open {pages[page]} on this laptop ↗
          </a>
        </div>
        {page === 0 && !mirrored && (
          <div className="grid gap-4 md:grid-cols-3">
            {stations.map((st, i) => (
              <button
                key={st.kind}
                className="ml-card p-5 text-left hover:ring-2 hover:ring-blue-300"
                onClick={() => selectPage(i + 1)}
              >
                <span className="block text-xs font-semibold uppercase text-[#3b6fc4]">
                  Station {i + 1} ↗
                </span>
                <strong className="my-2 block">{st.title}</strong>
                {hubs.flatMap(
                  (h) =>
                    h.status.nodes?.filter((n) => n.kind === st.kind) ?? [],
                ).length === 0 && <small>No station report</small>}
                {hubs.map((h) =>
                  h.status.nodes
                    ?.filter((n) => n.kind === st.kind)
                    .map((n) => (
                      <small className="block" key={h.id + n.node_id}>
                        {h.device_name} · {n.board ?? n.node_id} · Last link{" "}
                        {n.link} · {when(h.status_at)}
                      </small>
                    )),
                )}
              </button>
            ))}
          </div>
        )}
        {!mirrored && hubs.length > 0 && (
        <p className="text-sm text-gray-600">
          No laptop dashboard copy received yet. Update the hub laptop&apos;s
          status sync (crm/iot/status_sync.py) to send it.{" "}
          {
            [
              "USB connections and safety controls are available on the hub laptop.",
              "Raw HX711 readings and stop inputs are available on the hub laptop.",
              "See the hub laptop for optical inputs and outlet controls.",
              "Pump events show recorded changes. Check current level and pump feedback on the laptop.",
              "Reported signals include station links and component status. Raw serial frames stay on the laptop.",
              "Sketch previews and supervised uploads are available on the hub laptop.",
              "CPU and RAM history is available on the hub laptop.",
              "Filter site events below to review grade history.",
            ][page]
          }
        </p>
        )}
        {station && station.unit && !mirrored && (
          <Trend events={events} field={station.field} unit={station.unit} />
        )}
        {error && (
          <div className="rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-4 py-3 text-sm text-[#962f21]">
            {error}
          </div>
        )}

        {hubs.length === 0 && !error && (
          <div className="ml-card p-6 text-sm text-[#6b6b78]">
            No hub has reported yet. Issue a key in Settings, put it in the
            hub&apos;s{" "}
            <span className="font-mono-code">crm/iot/config/hub.env</span> and
            run{" "}
            <span className="font-mono-code">python3 -m hub_agent doctor</span>{" "}
            on the hub laptop.
          </div>
        )}

        {(page !== 7 || mirrored) && (
          <div
            className={`grid grid-cols-1 gap-6 ${mirrored ? "" : "xl:grid-cols-2"}`}
          >
            {hubs.map((h) => {
              const stream = h.streams[0];
              const nodes = (h.status.nodes ?? []).filter(
                (n) => !station || n.kind === station.kind,
              );
              const age = h.status_at
                ? Math.floor((Date.now() - Date.parse(h.status_at)) / 1000)
                : NaN;
              const stale =
                !!error ||
                !h.online ||
                !Number.isFinite(age) ||
                age < 0 ||
                age > 360;
              const behind = stream ? stream.max_seq - stream.acked_seq : 0;
              const dash = h.status.dashboard;
              const dashAge = dash
                ? Math.floor(Date.now() / 1000 - dash.at)
                : NaN;
              return (
                <section key={h.id} className="ml-card space-y-4 p-6">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Radio className="h-5 w-5 text-[#3b6fc4]" />
                      <h2 className="text-base font-bold">{h.device_name}</h2>
                      {h.status.mode && (
                        <span className="rounded border border-[#ebe8f0] px-1.5 py-0.5 text-xs uppercase text-[#6b6b78]">
                          {h.status.mode}
                        </span>
                      )}
                    </div>
                    <span
                      className={`rounded-full border px-2.5 py-1 text-xs font-semibold ${
                        h.online ? LINK_STYLE.ok : LINK_STYLE.lost
                      }`}
                    >
                      {h.online ? "Online" : "Offline"} · last contact{" "}
                      {when(h.last_seen_at)}
                    </span>
                  </div>

                  {h.open_faults.length > 0 ? (
                    <div className="flex items-start gap-2 rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-3 py-2 text-sm text-[#962f21]">
                      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>
                        Open faults:{" "}
                        <span className="font-mono-code">
                          {h.open_faults.join(", ")}
                        </span>
                        . Check the equipment on site before a manual reset.
                      </span>
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 text-sm text-[#175438]">
                      <CheckCircle2 className="h-4 w-4" /> No open faults
                      reported.
                    </div>
                  )}

                  <div
                    className={
                      stale ? "font-bold text-red-800" : "font-semibold"
                    }
                  >
                    {h.status.practice && "PRACTICE · Simulated · "}
                    {stale
                      ? "Stale · last known values"
                      : "Latest snapshot"} ·{" "}
                    {age >= 0 ? age + "s ago" : "time unknown"}
                  </div>
                  {dash && (
                    <>
                      <div
                        className={
                          dashAge > 60 || !!error
                            ? "font-bold text-red-800"
                            : "text-sm text-[#6b6b78]"
                        }
                      >
                        Laptop dashboard copy ·{" "}
                        {dashAge > 60 || !!error
                          ? "Stale · last known values · "
                          : ""}
                        taken {new Date(dash.at * 1000).toLocaleString()}
                      </div>
                      <LaptopDashboardView
                        d={dash}
                        page={page}
                        onOpen={selectPage}
                      />
                    </>
                  )}
                  {page !== 5 && !dash && (
                    <div className="grid gap-2 md:grid-cols-2">
                      {h.status.components?.map((c) => (
                        <div
                          key={c.name}
                          className="rounded-lg border p-3 text-sm"
                        >
                          <strong>{c.name}</strong> ·{" "}
                          <span
                            className={
                              stale
                                ? "text-gray-600"
                                : ["Fault", "Offline"].includes(c.status)
                                  ? "text-red-800"
                                  : c.status === "Healthy"
                                    ? "text-green-800"
                                    : "text-amber-800"
                            }
                          >
                            {stale ? "Last reported " : ""}
                            {c.status}
                          </span>
                          <p>{c.detail}</p>
                          <small>
                            {c.at
                              ? new Date(c.at * 1000).toLocaleString()
                              : "No sample"}
                          </small>
                        </div>
                      ))}
                      {!h.status.components?.length && (
                        <p>Component diagnostics unavailable</p>
                      )}
                    </div>
                  )}
                  <ul className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                    {nodes.map((n) => (
                      <li
                        key={n.node_id}
                        className={`rounded-lg border px-3 py-2 text-sm ${LINK_STYLE[n.link]}`}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold">
                            {NODE_LABEL[n.kind] ?? n.kind}
                          </span>
                          <span className="text-xs font-semibold uppercase">
                            {n.link}
                          </span>
                        </div>
                        <div className="font-mono-code text-xs opacity-80">
                          {n.board ?? n.node_id}
                          {n.firmware ? ` · ${n.firmware.slice(0, 12)}` : ""}
                        </div>
                      </li>
                    ))}
                    {nodes.length === 0 && (
                      <li className="text-sm text-[#6b6b78]">
                        No status report received yet.
                      </li>
                    )}
                  </ul>

                  {page === 5 &&
                    nodes.map((n) => (
                      <p key={n.node_id} className="break-all text-sm">
                        {n.node_id} · Firmware {n.firmware ?? "Unknown"}
                      </p>
                    ))}
                  {!station && page !== 4 && (
                    <dl className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs text-[#3b3b46] sm:grid-cols-4">
                      <dt>Hub build</dt>
                      <dd>{h.status.hub_version?.slice(0, 12) ?? "Unknown"}</dd>
                      <dt>Maintenance</dt>
                      <dd>
                        {h.status.maintenance == null
                          ? "Unknown"
                          : h.status.maintenance
                            ? "Locked"
                            : "Clear"}
                      </dd>
                      <dt>Supply</dt>
                      <dd>
                        {h.status.undervoltage == null
                          ? "Unknown"
                          : h.status.undervoltage
                            ? "Low voltage"
                            : "Normal"}
                      </dd>
                      <dt>CPU temperature</dt>
                      <dd>
                        {h.status.temperature_c == null
                          ? "—"
                          : h.status.temperature_c.toFixed(1) + " °C"}
                      </dd>
                      <dt>Free disk / available RAM</dt>
                      <dd>
                        {h.status.disk_free_mb ?? "—"} /{" "}
                        {h.status.memory_available_mb ?? "—"} MiB
                      </dd>
                      <dt className="text-[#6b6b78]">Agent</dt>
                      <dd className="font-mono-code">
                        {h.agent_version ?? "—"}
                      </dd>
                      <dt className="text-[#6b6b78]">Status report</dt>
                      <dd>{when(h.status_at)}</dd>
                      <dt className="text-[#6b6b78]">Events received</dt>
                      <dd className="font-mono-code">
                        {stream
                          ? `${stream.acked_seq}${behind ? ` (+${behind} after a gap)` : ""}`
                          : "0"}
                      </dd>
                      <dt className="text-[#6b6b78]">Waiting on hub</dt>
                      <dd className="font-mono-code">
                        {h.status.outbox_pending ?? "—"}
                      </dd>
                      <dt className="text-[#6b6b78]">Quarantined</dt>
                      <dd className="font-mono-code">{h.quarantined_events}</dd>
                      <dt className="text-[#6b6b78]">SMS</dt>
                      <dd>{h.status.sms_live ? "live" : "dry run"}</dd>
                    </dl>
                  )}
                </section>
              );
            })}
          </div>
        )}

        {(station || page === 7 || page === 0) && (
          <section className="ml-card space-y-3 p-6">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold">Received events</h2>
              {!station && (
                <div
                  className="flex flex-wrap gap-1"
                  role="tablist"
                  aria-label="Event filter"
                >
                  {FILTERS.map((f) => (
                    <button
                      key={f.key}
                      type="button"
                      role="tab"
                      aria-selected={filter === f.key}
                      onClick={() => {
                        if (filter !== f.key) {
                          request.current++;
                          setEvents([]);
                          setFilter(f.key);
                        }
                      }}
                      className={`min-h-[36px] rounded-md border px-3 text-xs font-semibold ${
                        filter === f.key
                          ? "border-[#3b6fc4] bg-[#3b6fc4] text-white"
                          : "border-[#ebe8f0] bg-white text-[#3b3b46]"
                      }`}
                    >
                      {f.label}
                    </button>
                  ))}
                </div>
              )}
            </div>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="text-xs text-[#6b6b78]">
                  <tr>
                    <th className="py-2 pr-3 font-semibold">Seq</th>
                    <th className="py-2 pr-3 font-semibold">Hub time</th>
                    <th className="py-2 pr-3 font-semibold">Event</th>
                    <th className="py-2 pr-3 font-semibold">Batch</th>
                    <th className="py-2 pr-3 font-semibold">Detail</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#efedf3]">
                  {events.map((e) => (
                    <tr
                      key={e.event_id}
                      className={
                        e.projection === "quarantined" ? "bg-[#fbf3e4]" : ""
                      }
                    >
                      <td className="py-2 pr-3 font-mono-code text-xs">
                        {e.seq}
                      </td>
                      <td className="py-2 pr-3 text-xs">
                        {new Date(e.event_time).toLocaleString()}
                        {!e.clock_synced && (
                          <span
                            className="ml-1 text-[#8a510c]"
                            title="Hub clock was not synchronised"
                          >
                            (clock?)
                          </span>
                        )}
                      </td>
                      <td className="py-2 pr-3 font-mono-code text-xs">
                        {e.event_type}
                      </td>
                      <td className="py-2 pr-3 font-mono-code text-xs">
                        {e.batch_code ?? "—"}
                      </td>
                      <td className="py-2 pr-3 text-xs">
                        {e.projection === "quarantined" ? (
                          <span className="text-[#8a510c]">
                            Not used: {e.projection_error}
                          </span>
                        ) : (
                          describeEvent(e)
                        )}
                      </td>
                    </tr>
                  ))}
                  {events.length === 0 && (
                    <tr>
                      <td
                        colSpan={5}
                        className="py-4 text-center text-sm text-[#6b6b78]"
                      >
                        No events for this filter.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </div>
    </AppShell>
  );
}
