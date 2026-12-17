"use client";

// Home dashboard. Every figure comes from GET /api/v1/sites/{id}/dashboard (real records
// only); empty states explain what will fill each card. Layout follows the 2026-12 UI refresh.

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  CalendarClock,
  ChevronDown,
  FlaskConical,
  Plus,
  ShieldCheck,
  Sparkle,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import {
  MiniDailyBars,
  PassBar,
  PipelineRing,
  STAGES,
  StageSteps,
  WaterWeekChart,
  fmtL,
} from "@/components/dashboard/Charts";
import { SiteFeed } from "@/components/dashboard/SiteFeed";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import type { DashboardSummary, Site } from "@/lib/types";

function greeting(): string {
  const h = new Date().getHours();
  if (h < 12) return "Good morning";
  if (h < 17) return "Good afternoon";
  return "Good evening";
}

function KpiCard({
  title,
  value,
  note,
  children,
}: {
  title: string;
  value: string;
  note: string;
  children: React.ReactNode;
}) {
  return (
    <section className="ml-card flex flex-col p-4 sm:p-5">
      <h3 className="flex items-center gap-2 text-sm text-[#3b3b46]">
        <Sparkle className="h-4 w-4 text-[#6b6b78]" strokeWidth={1.75} aria-hidden="true" />
        {title}
      </h3>
      <p className="mt-1.5 text-[1.85rem] font-semibold leading-tight tracking-tight tabular">{value}</p>
      <p className="text-xs text-[#6b6b78]">{note}</p>
      <div className="mt-auto pt-3">{children}</div>
    </section>
  );
}

export default function DashboardPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [days, setDays] = useState(7);
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [firstName, setFirstName] = useState<string | null>(null);
  const [faultsOnly, setFaultsOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    crmApi
      .me()
      .then((r) => setFirstName(r.user.full_name.split(" ")[0] ?? null))
      .catch(() => setFirstName(null));
    const loadSites = () => {
      crmApi
        .listSites()
        .then((list) => {
          setSites(list);
          if (list[0]) setSiteId(list[0].id);
        })
        .catch((err) => setError(err instanceof Error ? err.message : "Connect the API to load sites"));
    };
    loadSites();
    return subscribeDemo(loadSites);
  }, []);

  const load = useCallback(() => {
    if (!siteId) return;
    crmApi
      .getDashboard(siteId, days)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load the dashboard"));
  }, [siteId, days]);

  useEffect(() => {
    load();
    const t = setInterval(load, 60_000);
    const unsub = subscribeDemo(load);
    return () => {
      clearInterval(t);
      unsub();
    };
  }, [load]);

  const site = sites.find((s) => s.id === siteId);
  const reusable = data ? data.water_totals.A + data.water_totals.B : 0;
  const allWater = data ? data.water_totals.A + data.water_totals.B + data.water_totals.C : 0;
  const testsWeek = data ? data.tests_in_period.Pass + data.tests_in_period.Fail : 0;
  const testsAll = data ? data.tests_all_time.Pass + data.tests_all_time.Fail : 0;
  const passRateAll = testsAll ? Math.round((data!.tests_all_time.Pass / testsAll) * 1000) / 10 : null;
  const lotsTotal = useMemo(
    () => (data ? STAGES.reduce((n, s) => n + (data.lots_by_status[s.key] ?? 0), 0) : 0),
    [data]
  );
  const periodLabel = days === 7 ? "this week" : `last ${days} days`;

  return (
    <AppShell>
      <div className="grid grid-cols-1 items-start gap-5 xl:grid-cols-[minmax(280px,0.34fr)_minmax(0,1fr)]">
        {/* Left: site feed (hub events), pinned to viewport height on desktop */}
        <div className="order-2 xl:sticky xl:top-5 xl:order-1 xl:h-[calc(100dvh-2.5rem)] xl:max-h-[780px]">
          <SiteFeed
            feed={data?.feed ?? []}
            hubsOnline={data?.hubs_online ?? 0}
            hubsTotal={data?.hubs_total ?? 0}
            faultsOnly={faultsOnly}
            onToggleFaults={() => setFaultsOnly((v) => !v)}
          />
        </div>

        {/* Right: greeting, KPIs, charts */}
        <div className="order-1 min-w-0 space-y-5 xl:order-2">
          <div className="flex flex-wrap items-end justify-between gap-4 pt-1">
            <div>
              <h1 className="text-[2rem] font-medium leading-tight tracking-tight sm:text-[2.35rem]">
                {greeting()}
                {firstName ? `, ${firstName}` : ""}{" "}
                <span aria-hidden="true">👋</span>
              </h1>
              <p className="mt-1 text-sm text-[#6b6b78]">
                {site ? `${site.site_code} · ${site.name} — here is ${periodLabel}.` : "Pick a site to begin."}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {sites.length > 1 && (
                <label className="relative">
                  <span className="sr-only">Site</span>
                  <select
                    value={siteId}
                    onChange={(e) => setSiteId(e.target.value)}
                    className="ml-btn-secondary appearance-none pr-9"
                  >
                    {sites.map((s) => (
                      <option key={s.id} value={s.id}>
                        {s.site_code} — {s.name}
                      </option>
                    ))}
                  </select>
                  <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2" />
                </label>
              )}
              <Link href="/batches" className="ml-btn-secondary">
                <Plus className="h-4 w-4" /> Log batch
              </Link>
            </div>
          </div>

          {error && (
            <div className="rounded-2xl border border-[#f1c7bf] bg-[#fdf1ee] px-4 py-3 text-sm text-[#8f2a1e]">
              {error}
            </div>
          )}

          <div className="grid grid-cols-1 gap-5 md:grid-cols-3">
            <KpiCard
              title="Reusable water"
              value={data ? fmtL(reusable) : "—"}
              note={`Grade A + B ${periodLabel}${allWater ? ` · ${Math.round((reusable / allWater) * 100)}% of graded` : ""}`}
            >
              {data && <MiniDailyBars days={data.water_by_day} />}
            </KpiCard>
            <KpiCard
              title="Strength tests passed"
              value={data ? `${data.tests_in_period.Pass} / ${testsWeek}` : "—"}
              note={testsWeek ? `${data!.tests_in_period.Fail} held ${periodLabel}` : `No tests recorded ${periodLabel}`}
            >
              {data && <PassBar pass={data.tests_in_period.Pass} fail={data.tests_in_period.Fail} />}
            </KpiCard>
            <KpiCard
              title="Lots released"
              value={data ? String(data.lots_by_status.Released) : "—"}
              note={
                data
                  ? `${data.lots_by_status.PendingTest} awaiting test · ${data.orders_in_period} order${
                      data.orders_in_period === 1 ? "" : "s"
                    } ${periodLabel}`
                  : ""
              }
            >
              {data && <StageSteps counts={data.lots_by_status} />}
            </KpiCard>
          </div>

          <div className="grid grid-cols-1 gap-5 2xl:grid-cols-[1.5fr_1fr]">
            <div className="min-w-0 space-y-5">
              <section className="ml-card p-5 sm:p-6">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-[1.05rem] font-medium">Water graded</h2>
                    <p className="mt-1 text-[1.75rem] font-semibold tracking-tight tabular">
                      {data ? fmtL(allWater) : "—"}
                    </p>
                  </div>
                  <label className="relative">
                    <span className="sr-only">Period</span>
                    <select
                      value={days}
                      onChange={(e) => setDays(Number(e.target.value))}
                      className="ml-btn-secondary appearance-none pr-9 text-sm"
                    >
                      <option value={7}>This week</option>
                      <option value={14}>Last 14 days</option>
                    </select>
                    <ChevronDown className="pointer-events-none absolute right-3 top-1/2 h-4 w-4 -translate-y-1/2" />
                  </label>
                </div>
                <div className="mt-4">{data && <WaterWeekChart key={days} days={data.water_by_day} />}</div>
              </section>

              <section className="ml-card p-5 sm:p-6">
                <div className="flex items-center justify-between gap-3">
                  <h2 className="text-[1.05rem] font-medium">Waiting for a strength test</h2>
                  <Link href="/blocks" className="ml-btn-secondary text-sm">
                    Open release gate
                  </Link>
                </div>
                <ul className="mt-4 space-y-2.5">
                  {data && data.pending_tests.length === 0 && (
                    <li className="rounded-2xl bg-[#f6f5f9] px-4 py-4 text-sm text-[#6b6b78]">
                      No lots are waiting. Lots appear here when curing ends and they move to
                      &ldquo;Awaiting test&rdquo;.
                    </li>
                  )}
                  {data?.pending_tests.map((l) => (
                    <li key={l.id} className="flex items-center gap-3 rounded-2xl bg-[#f6f5f9] px-4 py-3">
                      <span className="flex h-10 w-10 items-center justify-center rounded-full bg-white">
                        <FlaskConical className="h-4 w-4" strokeWidth={1.75} />
                      </span>
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-mono-code text-sm">{l.lot_code}</p>
                        <p className="flex items-center gap-1 text-xs text-[#6b6b78]">
                          <CalendarClock className="h-3 w-3" />
                          Awaiting test since{" "}
                          {new Date(l.since).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" })}
                        </p>
                      </div>
                      <span className="rounded-full bg-white px-3 py-1 text-xs font-medium tabular">
                        {l.quantity} blocks
                      </span>
                    </li>
                  ))}
                </ul>
              </section>
            </div>

            <section className="ml-card flex flex-col p-5 sm:p-6">
              <div className="flex items-center justify-between gap-3">
                <h2 className="text-[1.05rem] font-medium">Lot pipeline</h2>
                <span className="rounded-full border border-[#ebe8f0] px-3 py-1.5 text-xs text-[#6b6b78]">
                  {lotsTotal} lot{lotsTotal === 1 ? "" : "s"}
                </span>
              </div>
              <div className="flex flex-1 items-center py-2">
                {data && (
                  <PipelineRing
                    counts={data.lots_by_status}
                    centerLabel="Strength pass rate"
                    centerValue={passRateAll === null ? "—" : `${passRateAll}%`}
                  />
                )}
              </div>
              {data && data.lots_by_status.Held > 0 && (
                <p className="mb-3 flex items-center gap-2 rounded-xl bg-[#fdf1ee] px-3 py-2 text-xs text-[#8f2a1e]">
                  <AlertTriangle className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>
                    <b className="font-medium">{data.lots_by_status.Held} held</b> after a failed test,
                    never dispatched.
                  </span>
                </p>
              )}
              <ul className="grid grid-cols-5 gap-1.5">
                {STAGES.map((s) => (
                  <li key={s.key} className="pb-2 text-right" style={{ borderBottom: `3px solid ${s.color}` }}>
                    <p className="truncate text-[11px] text-[#6b6b78]" title={s.label}>{s.short}</p>
                    <p className="text-sm font-medium tabular">{data?.lots_by_status[s.key] ?? 0}</p>
                  </li>
                ))}
              </ul>
              <p className="mt-3 flex items-center gap-1.5 text-[11px] text-[#9a99a6]">
                <ShieldCheck className="h-3.5 w-3.5" /> Only Released lots can be dispatched.
              </p>
            </section>
          </div>
        </div>
      </div>
    </AppShell>
  );
}
