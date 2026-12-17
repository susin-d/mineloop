"use client";

// Site hubs: the laptop dashboard's eight views, mirrored read-only (D-85, D-86).
// Layout and look follow the hub's own pages in code/hub/web. The CRM never sends
// commands to site hardware (D-27).
// Contracts: crm/iot/contract/hub_dashboard.schema.json, hub_events.schema.json

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { RefreshCw } from "lucide-react";
import { AppShell, HUB_VIEWS } from "@/components/AppShell";
import { LaptopDashboardView } from "@/components/hubs/LaptopDashboard";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import { describeEvent } from "@/lib/events";
import type { HubEvent, HubHealth, NodeLink, Site } from "@/lib/types";

const LINK_TAG: Record<NodeLink, string> = {
  ok: "bg-[#dbf5e3] text-[#146041]",
  lost: "bg-[#ffded8] text-[#92241f]",
  unknown: "bg-[#edf0ef] text-[#495955]",
  disabled: "bg-[#edf0ef] text-[#495955]",
};

const NODE_LABEL: Record<string, string> = {
  pit: "Station 3 · Pit node",
  station1: "Station 1 · Mega",
  station2: "Station 2 · Uno",
  modem: "GSM modem",
  backup: "Backup controller",
};

const FILTERS = [
  { key: "", label: "All" },
  { key: "fault", label: "Faults" },
  { key: "water.graded", label: "Grading" },
  { key: "quarantined", label: "Quarantined" },
] as const;

const LOCAL_PATH = ["", "mega", "uno", "pit", "signals", "firmware", "health", "activity"];

function when(iso: string | null | undefined): string {
  return iso ? new Date(iso).toLocaleString() : "never";
}

export function HubsScreen({ page }: { page: number }) {
  const view = HUB_VIEWS[page];
  const request = useRef(0);
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [hubs, setHubs] = useState<HubHealth[]>([]);
  const [events, setEvents] = useState<HubEvent[]>([]);
  const [filter, setFilter] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [loaded, setLoaded] = useState(false);

  useEffect(() => {
    const loadSites = () => {
      crmApi
        .listSites()
        .then((list) => {
          setSites(list);
          if (list[0]) setSiteId(list[0].id);
          else setLoaded(true);
        })
        .catch((err) =>
          setError(err instanceof Error ? err.message : "Connect API to load sites"),
        );
    };
    loadSites();
    return subscribeDemo(loadSites);
  }, []);

  const load = useCallback(async () => {
    const id = ++request.current;
    if (!siteId) return;
    setLoading(true);
    try {
      const evFilter =
        filter === "quarantined" ? { projection: "quarantined" } : filter ? { type: filter } : {};
      const [h, ev] = await Promise.all([
        crmApi.listHubHealth(siteId),
        page === 7 ? crmApi.listHubEvents(siteId, { ...evFilter, limit: 100 }) : Promise.resolve([]),
      ]);
      if (id !== request.current) return;
      setHubs(h);
      setEvents(ev);
      setError(null);
    } catch (err) {
      if (id !== request.current) return;
      setError(err instanceof Error ? err.message : "Failed to load hub status");
    } finally {
      if (id === request.current) {
        setLoading(false);
        setLoaded(true);
      }
    }
  }, [siteId, filter, page]);

  useEffect(() => {
    load();
    const t = setInterval(load, 10_000);
    const unsub = subscribeDemo(load);
    return () => {
      clearInterval(t);
      unsub();
    };
  }, [load]);

  const first = hubs.find((h) => h.status.dashboard)?.status.dashboard;
  const mode = !first
    ? "NO COPY"
    : first.disconnected
      ? "USB MONITOR"
      : "BENCH · LOCAL";

  return (
    <AppShell>
      <div className="mx-auto max-w-[1280px] space-y-4 pb-10 text-sm text-[#1b1b22] md:px-2">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="m-0 text-[clamp(24px,4vw,36px)] font-semibold tracking-[-1px]">
            {view.label}
          </h1>
          <span className="rounded-full bg-[#e9ddfb] px-3 py-1.5 text-[13px] font-bold tracking-[1px]">
            {mode}
          </span>
          <div className="ml-auto flex items-center gap-2">
            {sites.length > 1 && (
              <select
                aria-label="Select quarry site"
                value={siteId}
                onChange={(e) => {
                  request.current++;
                  setHubs([]);
                  setEvents([]);
                  setSiteId(e.target.value);
                }}
                className="min-h-[43px] rounded-full border border-[#d9d5e2] bg-white px-3.5 font-semibold"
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
              disabled={loading}
              className="inline-flex min-h-[43px] items-center gap-2 rounded-full border border-[#d9d5e2] bg-white px-3.5 font-semibold text-[#252337] hover:bg-[#e9ddfb] disabled:opacity-45"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
        </div>

        {/* Phones have no sidebar: the same eight views as a scrolling strip. */}
        <nav
          aria-label="Site hub views"
          className="-mx-3 flex gap-1 overflow-x-auto px-3 pb-1 md:hidden"
        >
          {HUB_VIEWS.map((v, i) => (
            <Link
              key={v.href}
              href={v.href}
              aria-current={i === page ? "page" : undefined}
              className={`shrink-0 rounded-[14px] px-3 py-2 text-xs font-medium ${
                i === page ? "bg-[#252337] text-white" : "bg-white text-[#3b3b46]"
              }`}
            >
              {v.label}
            </Link>
          ))}
        </nav>

        {error && (
          <div role="alert" className="sticky top-0 z-[2] bg-[#fff0c7] px-[5%] py-3 font-[650]">
            {error} · showing last known values
          </div>
        )}

        {loaded && hubs.length === 0 && !error && (
          <section className="rounded-[22px] border border-[#ebe8f0] bg-white p-5 shadow-[var(--ml-shadow)]">
            <h2 className="mb-3 text-lg font-semibold">No hub has reported yet</h2>
            <p className="text-[#646473]">
              Issue a key in Settings, put it in the hub&apos;s{" "}
              <span className="font-mono-code">crm/iot/config/hub.env</span>, and start the
              status sync on the hub laptop.
            </p>
          </section>
        )}

        {hubs.map((h) => {
          const dash = h.status.dashboard;
          const age = dash ? Math.floor(Date.now() / 1000 - dash.at) : NaN;
          const stale = !!error || !h.online || !(age <= 60);
          return (
            <div key={h.id} className="space-y-4">
              {hubs.length > 1 && (
                <h2 className="mt-6 text-lg font-semibold">{h.device_name}</h2>
              )}
              {h.open_faults.length > 0 && (
                <div role="alert" className="rounded-[22px] border-l-[5px] border-[#b8372f] bg-white px-5 py-4 font-semibold text-[#92241f] shadow-[var(--ml-shadow)]">
                  Open faults: <span className="font-mono-code">{h.open_faults.join(", ")}</span>.
                  Check the equipment on site before a manual reset.
                </div>
              )}
              {dash ? (
                <LaptopDashboardView
                  d={dash}
                  page={page}
                  stale={stale}
                  updated={
                    (stale ? "Stale · last known values · " : "") +
                    `Laptop copy ${new Date(dash.at * 1000).toLocaleTimeString()} · ${h.device_name}`
                  }
                />
              ) : (
                <section className="rounded-[22px] border border-l-[5px] border-[#ebe8f0] border-l-[#d39322] bg-white px-5 py-4 shadow-[var(--ml-shadow)]">
                  <h2 className="mb-1 text-lg font-semibold">No laptop dashboard copy yet</h2>
                  <p className="text-[#646473]">
                    {h.device_name} · last contact {when(h.last_seen_at)}. Restart the status
                    sync on the hub laptop to send its dashboard here.
                  </p>
                </section>
              )}
              {page === 6 && <SyncCard h={h} />}
            </div>
          );
        })}

        {page === 7 && (
          <section className="rounded-[22px] border border-[#ebe8f0] bg-white p-5 shadow-[var(--ml-shadow)]">
            <div className="mb-3 flex flex-wrap items-center gap-2">
              <h2 className="m-0 text-lg font-semibold">Events received by the CRM</h2>
              <div className="ml-auto flex flex-wrap gap-1" role="tablist" aria-label="Event filter">
                {FILTERS.map((f) => (
                  <button
                    key={f.key}
                    type="button"
                    role="tab"
                    aria-selected={filter === f.key}
                    onClick={() => {
                      if (filter === f.key) return;
                      request.current++;
                      setEvents([]);
                      setFilter(f.key);
                    }}
                    className={`min-h-[36px] rounded-full border px-3 text-xs font-semibold ${
                      filter === f.key
                        ? "border-[#252337] bg-[#252337] text-white"
                        : "border-[#d9d5e2] bg-white text-[#252337] hover:bg-[#e9ddfb]"
                    }`}
                  >
                    {f.label}
                  </button>
                ))}
              </div>
            </div>
            <ul className="max-h-[275px] overflow-auto">
              {events.map((e) => (
                <li
                  key={e.event_id}
                  className={`border-b border-[#eee] py-[9px] ${e.projection === "quarantined" ? "bg-[#fff0c7]" : ""}`}
                >
                  <span className="text-[#646473]">
                    {new Date(e.event_time).toLocaleString()}
                    {!e.clock_synced && " (clock?)"}
                  </span>{" "}
                  · <span className="font-mono-code">{e.event_type}</span>
                  {e.batch_code && <> · {e.batch_code}</>} ·{" "}
                  {e.projection === "quarantined"
                    ? `Not used: ${e.projection_error}`
                    : describeEvent(e)}
                </li>
              ))}
              {events.length === 0 && <li className="text-[#646473]">No events for this filter.</li>}
            </ul>
          </section>
        )}

        <p className="text-xs text-[#646473]">
          Read-only copy. Equipment controls, port roles, lab entries and firmware uploads stay
          on the hub laptop:{" "}
          <a
            className="font-semibold text-[#252337] underline"
            target="_blank"
            rel="noreferrer"
            href={`http://127.0.0.1:5000/${LOCAL_PATH[page]}`}
          >
            open {view.label} on the laptop ↗
          </a>
        </p>
      </div>
    </AppShell>
  );
}

function SyncCard({ h }: { h: HubHealth }) {
  const stream = h.streams[0];
  const behind = stream ? stream.max_seq - stream.acked_seq : 0;
  const rows: [string, string][] = [
    ["Contact", `${h.online ? "Online" : "Offline"} · ${when(h.last_seen_at)}`],
    ["Status report", when(h.status_at)],
    ["Hub build", h.status.hub_version?.slice(0, 12) ?? "Unknown"],
    ["Agent", h.agent_version ?? "—"],
    [
      "Events received",
      stream ? `${stream.acked_seq}${behind ? ` (+${behind} after a gap)` : ""}` : "0",
    ],
    ["Waiting on hub", String(h.status.outbox_pending ?? "—")],
    ["Quarantined", String(h.quarantined_events)],
    ["SMS", h.status.sms_live ? "live" : "dry run"],
  ];
  return (
    <section className="rounded-[22px] border border-[#ebe8f0] bg-white p-5 shadow-[var(--ml-shadow)]">
      <h2 className="mb-3 text-lg font-semibold">CRM sync</h2>
      <dl className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,150px),1fr))] gap-2.5">
        {rows.map(([k, v]) => (
          <div key={k} className="rounded-xl bg-[#f4f4f8] p-3.5">
            <dt className="text-[13px] text-[#52596b]">{k}</dt>
            <dd className="mt-1.5 font-semibold">{v}</dd>
          </div>
        ))}
      </dl>
      <ul className="mt-3">
        {(h.status.nodes ?? []).map((n) => (
          <li
            key={n.node_id}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-[18px] border-t border-[#e6e5ec] py-[13px]"
          >
            <span>
              <strong>{NODE_LABEL[n.kind] ?? n.kind}</strong>
              <small className="block text-[#646473]">
                {n.board ?? n.node_id}
                {n.firmware ? ` · ${n.firmware.slice(0, 12)}` : ""}
              </small>
            </span>
            <b className={`rounded-[14px] px-[9px] py-1 text-xs ${LINK_TAG[n.link]}`}>{n.link}</b>
          </li>
        ))}
      </ul>
    </section>
  );
}
