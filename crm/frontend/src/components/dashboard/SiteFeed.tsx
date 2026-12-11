"use client";

// Site feed: what the site hub reported, newest at the bottom, in chat-bubble form.
// Events done by a person on site (batch started, fault cleared) sit on the right.
// The box at the bottom filters the feed; it does not send anything to the site (D-27).

import Link from "next/link";
import { useEffect, useMemo, useRef, useState } from "react";
import { AlertTriangle, ListFilter, Radio, Search, X } from "lucide-react";
import { describeEvent, isFault, personOf } from "@/lib/events";
import type { DashboardSummary } from "@/lib/types";

type Feed = DashboardSummary["feed"];

function initials(name: string): string {
  const p = name.trim().split(/\s+/);
  return ((p[0]?.[0] ?? "") + (p[1]?.[0] ?? "")).toUpperCase() || "OP";
}

function time(iso: string): string {
  const d = new Date(iso);
  const today = new Date();
  const sameDay = d.toDateString() === today.toDateString();
  return sameDay
    ? d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
    : d.toLocaleString([], { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

export function SiteFeed({
  feed,
  hubsOnline,
  hubsTotal,
  faultsOnly,
  onToggleFaults,
}: {
  feed: Feed;
  hubsOnline: number;
  hubsTotal: number;
  faultsOnly: boolean;
  onToggleFaults: () => void;
}) {
  const [q, setQ] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  const items = useMemo(() => {
    const needle = q.trim().toLowerCase();
    return feed
      .filter((e) => !faultsOnly || e.event_type.startsWith("fault"))
      .filter((e) => {
        if (!needle) return true;
        return (
          describeEvent(e).toLowerCase().includes(needle) ||
          (e.batch_code ?? "").toLowerCase().includes(needle)
        );
      });
  }, [feed, q, faultsOnly]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [items.length]);

  return (
    <section className="ml-card-soft relative flex h-full min-h-[560px] flex-col overflow-hidden" aria-label="Site feed">
      <div className="flex items-center gap-3 px-5 pt-5">
        <button
          type="button"
          onClick={onToggleFaults}
          aria-pressed={faultsOnly}
          title={faultsOnly ? "Show all events" : "Show faults only"}
          className={`ml-icon-btn h-10 w-10 ${faultsOnly ? "!bg-[#1b1b22] !text-white" : ""}`}
        >
          <ListFilter className="h-4 w-4" strokeWidth={1.75} />
        </button>
        <div className="min-w-0 flex-1">
          <h2 className="text-[1.05rem] font-medium">Site feed</h2>
          <p className="truncate text-xs text-[#6b6b78]">
            {hubsTotal === 0
              ? "No hub connected yet"
              : `${hubsOnline} of ${hubsTotal} hub${hubsTotal === 1 ? "" : "s"} online`}
            {faultsOnly ? " · faults only" : ""}
          </p>
        </div>
        <Link href="/hubs" className="ml-icon-btn h-10 w-10" title="Open Site hubs" aria-label="Open Site hubs">
          <Radio className="h-4 w-4" strokeWidth={1.75} />
        </Link>
      </div>

      <div className="relative flex-1 overflow-y-auto px-5 pb-28 pt-6" role="log" aria-live="polite">
        {items.length === 0 && (
          <div className="mt-10 flex flex-col items-center gap-3 text-center">
            <span className="ml-orb h-14 w-14 rounded-full" />
            <p className="max-w-[260px] text-sm text-[#6b6b78]">
              {feed.length === 0
                ? "Nothing reported yet. Once the site hub is connected, grading, pump and fault events appear here."
                : "No events match this filter."}
            </p>
          </div>
        )}
        <ol className="space-y-5">
          {items.map((e) => {
            const person = personOf(e);
            const fault = isFault(e);
            const text = describeEvent(e);
            if (person) {
              return (
                <li key={`${e.seq}-${e.event_time}`} className="flex justify-end gap-3">
                  <div className="flex max-w-[82%] flex-col items-end gap-1">
                    <p className="ml-bubble-me rounded-[18px] rounded-tr-md px-4 py-2.5 text-sm text-[#1b1b22]">
                      {text}
                    </p>
                    <span className="text-[11px] text-[#9a99a6]">{time(e.event_time)}</span>
                  </div>
                  <span
                    className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#f3e3c9] to-[#e8d2f3] text-xs font-semibold ring-2 ring-white"
                    title={person}
                  >
                    {initials(person)}
                  </span>
                </li>
              );
            }
            return (
              <li key={`${e.seq}-${e.event_time}`} className="flex gap-3">
                <span className="ml-orb mt-1 h-10 w-10 shrink-0 rounded-full" aria-hidden="true" />
                <div className="max-w-[85%]">
                  <p className="mb-1 flex items-center gap-2 text-[11px] font-medium text-[#3b3b46]">
                    Site hub <span className="font-normal text-[#9a99a6]">{time(e.event_time)}</span>
                  </p>
                  <p
                    className={`text-sm leading-relaxed ${
                      fault
                        ? "rounded-2xl border border-[#f1c7bf] bg-[#fdf1ee] px-3 py-2 text-[#8f2a1e]"
                        : e.projection === "quarantined"
                          ? "text-[#8a510c]"
                          : "text-[#1b1b22]"
                    }`}
                  >
                    {fault && <AlertTriangle className="mr-1.5 inline h-3.5 w-3.5 -translate-y-px" aria-label="Fault" />}
                    {text}
                    {e.projection === "quarantined" && " (not used: data did not match the contract)"}
                  </p>
                </div>
              </li>
            );
          })}
        </ol>
        <div ref={endRef} />
      </div>

      <div className="ml-glow-bottom pointer-events-none absolute inset-x-0 bottom-0 h-44" />
      <div className="absolute inset-x-4 bottom-4">
        <label className="flex h-14 items-center gap-2 rounded-full border border-white bg-white/90 pl-2 pr-2 shadow-sm backdrop-blur">
          <span className="flex h-10 w-10 items-center justify-center rounded-full text-[#6b6b78]">
            <Search className="h-4 w-4" />
          </span>
          <span className="sr-only">Filter the feed</span>
          <input
            value={q}
            onChange={(ev) => setQ(ev.target.value)}
            placeholder="Filter by batch, grade, fault…"
            className="h-full min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-[#9a99a6]"
          />
          {q && (
            <button type="button" onClick={() => setQ("")} className="ml-icon-btn h-10 w-10" aria-label="Clear filter">
              <X className="h-4 w-4" />
            </button>
          )}
        </label>
      </div>
    </section>
  );
}
