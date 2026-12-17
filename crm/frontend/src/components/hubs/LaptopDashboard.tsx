"use client";

// The laptop dashboard, drawn the way the hub draws it (code/hub/web: pages/*.html,
// ui/style.css), from the read-only copy the hub sends (D-85, D-86). Nothing here
// sends anything back to the hub (D-27).
// Contract: crm/iot/contract/hub_dashboard.schema.json

import Link from "next/link";
import { useState } from "react";
import type { ComponentStatus, LaptopDashboard } from "@/lib/types";

/* ---------- the hub stylesheet's building blocks, as Tailwind classes ---------- */

const SECTION =
  "min-w-0 rounded-[22px] border border-[#ebe8f0] bg-white p-5 shadow-[0_1px_2px_#1b1b220a,0_8px_24px_#281e500d] max-sm:p-[15px]";
const ARTICLE =
  "min-w-0 rounded-[22px] border border-[#ebe8f0] bg-white p-4 shadow-[0_1px_2px_#1b1b220a,0_8px_24px_#281e500d] [overflow-wrap:anywhere]";
const H2 = "mb-3 text-lg font-semibold";
const MUTED = "text-[#646473]";
const SELECT =
  "min-h-[43px] cursor-pointer rounded-full border border-[#d9d5e2] bg-white px-3.5 font-semibold text-[#252337]";
const GRID = "my-3.5 grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(min(100%,248px),1fr))]";

const TAG: Record<string, string> = {
  Healthy: "bg-[#dbf5e3] text-[#146041]",
  Recorded: "bg-[#dbf5e3] text-[#146041]",
  Passed: "bg-[#dbf5e3] text-[#146041]",
  Warning: "bg-[#fff0c7] text-[#795000]",
  Fault: "bg-[#ffded8] text-[#92241f]",
  Failed: "bg-[#ffded8] text-[#92241f]",
  Offline: "bg-[#384346] text-white",
};

function Tag({ status, className = "" }: { status: string; className?: string }) {
  return (
    <b
      className={`shrink-0 rounded-[14px] px-[9px] py-1 text-xs ${TAG[status] ?? "bg-[#edf0ef] text-[#495955]"} ${className}`}
    >
      {status}
    </b>
  );
}

const STATIONS = [
  { key: "Mega", href: "/hubs/mega", tile: "Station 1", title: "Dewatering · Mega 2560", bg: "bg-[#dcebfb]" },
  { key: "Uno", href: "/hubs/uno", tile: "Station 2", title: "Outlet grading · Uno", bg: "bg-[#e9ddfb]" },
  { key: "Pit", href: "/hubs/pit", tile: "Station 3", title: "Feed pump", bg: "bg-[#d8f2eb]" },
] as const;

const FIRMWARE: Record<string, [string, string]> = {
  mega: ["Mega 2560", "station1/mega_station1"],
  uno: ["Uno", "station2/uno_grader"],
  nodemcu: ["NodeMCU", "station3/pit_node"],
  unopit: ["Uno pit (backup)", "station3/uno_pit"],
};

const HEALTH_GROUPS: Record<string, string[]> = {
  Laptop: ["Hub host", "CPU", "RAM", "Storage", "Temperature", "Uptime"],
  GSM: ["GSM modem", "SIM status", "Signal strength", "Network registration"],
};

const INVENTORY: Record<string, string[]> = {
  Mega: ["Weighing tray", "TFT display (optional)", "Tare button (optional)"],
  Uno: ["Lab nephelometer", "5 V servo supply", "Servo capacitor", "HW-201 IR sensors (optional)"],
  Pit: [],
};

const clock = (t?: number | null) => (t ? new Date(t * 1000).toLocaleTimeString() : "—");
const stamp = (t?: number | null) => (t ? new Date(t * 1000).toLocaleString() : "—");
const unit = (v: unknown, suffix: string) => (v == null || v === "" ? null : `${v} ${suffix}`);
const flag = (v: boolean | null | undefined, on: string, off: string) =>
  v == null ? null : v ? on : off;

/* ---------------------------------- trend ---------------------------------- */

function Trend({
  label,
  values,
  tint,
}: {
  label: string;
  values: (number | null | undefined)[];
  tint: string;
}) {
  const valid = values.filter((v): v is number => Number.isFinite(v));
  let d = "";
  let pen = false;
  const lo = Math.min(...valid);
  const hi = Math.max(...valid);
  values.forEach((v, i) => {
    if (!Number.isFinite(v)) {
      pen = false;
      return;
    }
    const x = 3 + (234 * i) / Math.max(1, values.length - 1);
    const y = hi === lo ? 40 : 74 - (68 * ((v as number) - lo)) / (hi - lo);
    d += `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)} l.1 0 `;
    pen = true;
  });
  return (
    <article className={`${ARTICLE} flex flex-col gap-1.5 ${tint}`}>
      <strong>{label}</strong>
      <output className="text-[26px] font-semibold tabular-nums">{valid.at(-1) ?? "—"}</output>
      {valid.length ? (
        <>
          <svg
            viewBox="0 0 240 80"
            className="h-[85px] w-full bg-[linear-gradient(transparent_96%,#e5ece9_96%)] bg-[length:100%_25%]"
            role="img"
            aria-label={`${label} trend`}
          >
            <path d={d} fill="none" stroke="#257de0" strokeWidth={3} strokeLinecap="round" />
          </svg>
          <small className={MUTED}>
            Range {lo} – {hi} · {valid.length} samples
          </small>
        </>
      ) : (
        <p className="my-2">Awaiting readings</p>
      )}
    </article>
  );
}

/* --------------------------------- summary --------------------------------- */

function Summary({ d, stale, updated }: { d: LaptopDashboard; stale: boolean; updated: string }) {
  const count = (k: string) => d.components.filter((c) => c.status === k).length;
  const live = [d.link, d.mega.link, d.pit.link].filter(Boolean).length;
  const bad = !!d.fault || count("Fault") > 0 || count("Offline") > 0;
  const warn = count("Warning") > 0 || count("Unknown") > 0;
  const title = d.disconnected
    ? live
      ? `${live} of 3 stations reporting`
      : "No station reports"
    : d.fault
      ? "Safety lock active"
      : bad
        ? "Fault or offline component"
        : warn
          ? "Checks need attention"
          : "All checks passed";
  const issues = d.disconnected
    ? ""
    : d.components
        .filter((c) => c.status === "Fault" || c.status === "Offline")
        .map((c) => `${c.name} · ${c.status}`)
        .join(" / ");
  const alarm = [
    d.fault,
    d.ack ? "Acknowledged" : "",
    d.resetPending ? "Press Mega D4 now" : "",
    !d.disconnected && !d.commissioned ? "Commissioning required" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const border = stale
    ? "border-l-red-600"
    : bad
      ? "border-l-[#b8372f]"
      : warn
        ? "border-l-[#d39322]"
        : "border-l-[#589a7d]";
  return (
    <section className={`${SECTION} border-l-[5px] px-5 py-4 ${border}`}>
      <h2 className="m-0 text-lg font-semibold">{title}</h2>
      {!d.disconnected && (
        <p className="my-[5px]">
          Pump request {d.pit.cmd ?? "—"} · Relay {d.pit.pump ?? "unknown"} · Grade request{" "}
          {d.target ?? "—"} · Uno report {d.outlet ?? "unknown"}
        </p>
      )}
      {d.scanError && <p className="my-[5px]">{d.scanError}</p>}
      {issues && <p className="my-[5px]">{issues}</p>}
      {alarm && <p className="my-[5px] font-bold text-[#92241f]">{alarm}</p>}
      <small className={stale ? "font-bold text-red-700" : MUTED}>
        {updated} · Hub update {clock(d.at)} ·{" "}
        {["Healthy", "Warning", "Fault", "Offline", "Unknown"]
          .map((k) => `${count(k)} ${k}`)
          .join(" / ")}
      </small>
    </section>
  );
}

/* --------------------------------- stations -------------------------------- */

function stationState(d: LaptopDashboard, key: "Mega" | "Uno" | "Pit", detailed: boolean) {
  const online = key === "Mega" ? !!d.mega.link : key === "Pit" ? !!d.pit.link : !!d.link;
  const matches = d.ports.filter((p) => p.station === key);
  const value =
    key === "Mega"
      ? d.mega.scale?.grams != null
        ? `${d.mega.scale.grams} g`
        : `${d.mega.scale?.delta ?? d.mega.raw ?? "—"} counts`
      : key === "Uno"
        ? d.optical
          ? "Optical test"
          : `Outlet ${d.outlet ?? "unknown"}`
        : `Relay ${d.pit.pump ?? "unknown"}`;
  const detail =
    key === "Mega"
      ? `HX711 · Stop input ${d.mega.estop == null ? "unknown" : d.mega.estop ? "active" : "clear"}`
      : key === "Uno"
        ? d.optical
          ? "Diagnostic readings only"
          : d.disconnected
            ? "Outlet reported by board"
            : `Grade request ${d.target ?? "—"} · Manual grading`
        : (d.pit.board ?? "Pit node") +
          (detailed ? "" : ` · Level ${d.pit.level ?? "unknown"}`) +
          (detailed || d.pit.stop == null ? "" : d.pit.stop ? " · STOP pressed" : " · STOP released") +
          (d.disconnected ? "" : ` · Request ${d.pit.cmd ?? "—"}`);
  return {
    port:
      matches.map((p) => `${p.port} · ${p.status}`).join(" / ") ||
      (key === "Pit" && !d.disconnected ? "Signed Wi-Fi" : "No USB port"),
    value: online ? (detailed ? "Receiving" : value) : matches.length ? "No reading" : "Offline",
    detail: online
      ? detailed
        ? ""
        : detail
      : d.disconnected
        ? matches.length
          ? "Waiting for valid station data"
          : "Hardware disconnected"
        : "Waiting for fresh telemetry",
    frame: d.reported[key]
      ? `Last report ${clock(d.reported[key])}${d.frames[key] ? ` · Frame ${d.frames[key]}` : ""}`
      : "No report yet",
  };
}

function Overview({ d }: { d: LaptopDashboard }) {
  return (
    <>
      <div className="my-4 grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr))]">
        {STATIONS.map((st) => {
          const s = stationState(d, st.key, false);
          return (
            <Link
              key={st.key}
              href={st.href}
              className={`flex min-h-[148px] flex-col gap-0.5 rounded-[22px] px-[22px] py-5 text-inherit no-underline hover:shadow-[inset_0_0_0_2px_#252337] ${st.bg}`}
            >
              <span className="flex items-center justify-between text-base">
                <b className="font-semibold">{st.tile}</b>
                <span aria-hidden="true" className="text-[#5c5a6b]">
                  ↗
                </span>
              </span>
              <small className="block text-[13px] font-medium text-[#4f4d5e]">{s.port}</small>
              <div className="mt-auto pt-3 text-[21px] font-semibold tracking-[-0.5px]">{s.value}</div>
              <small className="block text-[13px] font-medium text-[#4f4d5e]">{s.detail}</small>
            </Link>
          );
        })}
      </div>
      <section className={`${SECTION} my-4 [overflow-wrap:anywhere]`}>
        <div className="flex flex-wrap items-center gap-[9px]">
          <h2 className="m-0 text-lg font-semibold">USB connections</h2>
          <small className={`ml-auto ${MUTED}`}>
            {d.scanError || `${d.ports.length} USB serial ports`}
          </small>
        </div>
        <div className="mb-3.5 mt-2">
          {d.ports.map((p) => (
            <div
              key={p.port}
              className="flex flex-wrap items-center gap-[9px] border-t border-[#ebe8f0] py-2.5"
            >
              <strong>{p.port}</strong>
              <span className="min-w-0">{p.description}</span>
              <Tag
                status={(p.station && p.station !== "Ignore" ? `${p.station} · ` : "") + p.status}
              />
            </div>
          ))}
          {!d.ports.length && <p className="my-2">{d.scanError || "No USB serial devices detected."}</p>}
        </div>
        <small className={MUTED}>
          Station ports receive only. Port roles are chosen on the hub laptop. See Health for GSM
          status results.
        </small>
      </section>
      <section className={SECTION}>
        <h2 className={H2}>Safety &amp; diagnostics</h2>
        <p className="m-0">
          Safe stop requests pump off and Grade C. Use the physical cutoff for emergencies.
          Diagnostics, acknowledge and reset are requested on the hub laptop.
        </p>
      </section>
    </>
  );
}

function Station({ d, index }: { d: LaptopDashboard; index: 0 | 1 | 2 }) {
  const st = STATIONS[index];
  const s = stationState(d, st.key, true);
  const sample = d.disconnected ? d.manualNtu.at(-1) : d.rows.at(-1);
  const manual = sample
    ? "ntu" in sample
      ? sample.ntu
      : (sample as { entered?: unknown }).entered
    : undefined;
  const sensors: Record<string, [string, string | null | undefined][]> = {
    Mega: [
      ["HX711 raw", unit(d.mega.raw, "counts")],
      ["Change from tare", unit(d.mega.scale?.delta, "counts")],
      ["Reported weight", unit(d.mega.scale?.grams, "g")],
      ["E-stop contact", flag(d.mega.estop, "Open", "Closed")],
      ["Reset edge", flag(d.mega.resetEdge, "Detected", "None")],
    ],
    Uno: [
      [
        "Last manual sample",
        sample ? (Number.isFinite(Number(manual)) ? unit(manual, "NTU") : "Unreadable") : null,
      ],
      ["Turbidity ADC", unit(d.optical?.adc, "counts")],
      ["Sensor voltage", unit(d.optical?.volts?.toFixed(2), "V")],
      ["IR sensor 1", d.optical?.s1],
      ["IR sensor 2", d.optical?.s2],
      ["IR test grade", d.optical?.grade],
      ["Reported outlet", d.outlet],
    ],
    Pit: [
      ["Level probe", d.pit.level === "full" ? "Full" : d.pit.level === "ok" ? "Probe dry" : null],
      ["Stop input", flag(d.pit.stop, "Pressed", "Released")],
      ["Relay output", d.pit.pump?.toUpperCase()],
      ["Pump flow", "Unmeasured"],
    ],
  };
  const parts: { name: string; status: ComponentStatus | "Recorded" }[] = d.components
    .filter((c) => c.station === st.key)
    .map((c) => ({
      name: c.name,
      status:
        c.name === "Manual reading" && d.disconnected && d.manualNtu.length ? "Recorded" : c.status,
    }));
  for (const name of INVENTORY[st.key]) {
    if (name.startsWith("HW-201") && d.optical?.s1) continue;
    parts.push({ name, status: "Unknown" });
  }
  const metric =
    d.mega.scale?.grams != null ? "grams" : d.mega.scale?.delta != null ? "delta" : "raw";
  const labels = { grams: "Weight (g)", delta: "Change from tare (counts)", raw: "HX711 counts" };
  return (
    <>
      <section className={SECTION}>
        <h2 className={H2}>{st.title}</h2>
        <div className={MUTED}>{s.port}</div>
        <div className="my-3.5 text-[21px] font-semibold tracking-[-0.5px]">{s.value}</div>
        {s.detail && <p>{s.detail}</p>}
        <p className={MUTED}>{s.frame}</p>
        <h3 className="mb-2 font-semibold">Sensor readings</h3>
        <dl className="mb-2.5 grid gap-2.5 [grid-template-columns:repeat(auto-fit,minmax(min(100%,150px),1fr))]">
          {sensors[st.key].map(([label, value]) => {
            const missing = value == null || value === "Unmeasured";
            return (
              <div key={label} className={`rounded-xl p-3.5 ${missing ? "bg-[#f4f4f8]" : "bg-[#e8f4ef]"}`}>
                <dt className="text-[13px] text-[#52596b]">{label}</dt>
                <dd className="mt-1.5 text-lg font-[650] tabular-nums">{value ?? "—"}</dd>
              </div>
            );
          })}
        </dl>
        <small className={MUTED}>
          — No current reading.{" "}
          {st.key === "Pit"
            ? "A dry reading can also mean an open wire. Relay status does not confirm flow."
            : st.key === "Uno"
              ? "ADC and IR values require their respective test sketches."
              : "Weight requires the calibrated TFT sketch."}
        </small>
        {st.key === "Mega" && (
          <div className={GRID}>
            <Trend
              label={labels[metric]}
              tint="bg-[#e9ddfb]"
              values={d.samples.map((x) =>
                metric === "raw" ? (x.raw ?? null) : (x.scale?.[metric] ?? null),
              )}
            />
          </div>
        )}
        {st.key === "Uno" && <Grading d={d} />}
        <div className="mt-2.5">
          <Link
            href="/hubs/signals"
            className="inline-flex min-h-[43px] items-center rounded-full border border-[#d9d5e2] bg-white px-3.5 font-semibold text-[#252337] no-underline hover:bg-[#e9ddfb]"
          >
            View signals ↗
          </Link>
        </div>
      </section>
      <section className={`${SECTION} mt-4`}>
        <div className="flex flex-wrap items-center gap-[9px]">
          <h2 className="m-0 text-lg font-semibold">Station components</h2>
          <small className={`ml-auto ${MUTED}`}>Hub update · {clock(d.at)}</small>
        </div>
        <ul className="my-3">
          {parts.map((p) => (
            <li
              key={p.name}
              className="grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-[18px] gap-y-1.5 border-t border-[#e6e5ec] py-[13px]"
            >
              <strong>{p.name}</strong>
              <Tag status={p.status} />
            </li>
          ))}
        </ul>
        <small className={MUTED}>
          Unknown means the hub cannot verify this component. Offline means reports have stopped or
          haven’t arrived.
        </small>
      </section>
    </>
  );
}

function Grading({ d }: { d: LaptopDashboard }) {
  const manual = d.disconnected;
  const values = manual
    ? d.manualNtu.map((r) => r.ntu)
    : d.rows.map((r) =>
        r.entered == null || String(r.entered).trim() === "" ? null : Number(r.entered),
      );
  return (
    <>
      <p className="mt-3">MANUAL GRADING – operator reads the lab nephelometer</p>
      <div className={GRID}>
        <Trend label="Manual NTU" tint="bg-[#dcebfb]" values={values} />
      </div>
      <h3 className="mb-2 font-semibold">Recent lab samples</h3>
      <ul className="font-mono-code text-[13px] leading-normal [overflow-wrap:anywhere]">
        {manual
          ? d.manualNtu
              .slice(-5)
              .reverse()
              .map((r) => (
                <li key={r.at} className="border-b border-[#eee] py-[9px]">
                  {stamp(r.at)} · {r.ntu} NTU{r.batch ? ` · ${r.batch}` : ""}
                </li>
              ))
          : d.rows
              .slice(-5)
              .reverse()
              .map((r, i) => (
                <li key={i} className="border-b border-[#eee] py-[9px]">
                  {r.time} · {r.entered} NTU → {r.jar}
                  {r.confirmed ? " · Board reported" : " · Unconfirmed"}
                </li>
              ))}
        {(manual ? d.manualNtu : d.rows).length === 0 && (
          <li className="py-[9px]">
            {manual ? "No lab readings saved yet." : "No samples graded this session."}
          </li>
        )}
      </ul>
    </>
  );
}

/* ---------------------------------- signals --------------------------------- */

function Signals({ d }: { d: LaptopDashboard }) {
  const [station, setStation] = useState("");
  const [direction, setDirection] = useState("");
  const rows = d.signals.filter(
    ([, name, dir]) => (!station || station === name) && (!direction || direction === dir),
  );
  return (
    <section className={SECTION}>
      <div className="flex flex-wrap items-center gap-[9px]">
        <h2 className="m-0 text-lg font-semibold">Signal monitor</h2>
        <select aria-label="Station" className={SELECT} value={station} onChange={(e) => setStation(e.target.value)}>
          <option value="">All stations</option>
          <option>Pit</option>
          <option>Mega</option>
          <option>Uno</option>
        </select>
        <select aria-label="Direction" className={SELECT} value={direction} onChange={(e) => setDirection(e.target.value)}>
          <option value="">Both directions</option>
          <option>TX</option>
          <option>RX</option>
        </select>
      </div>
      <p className="my-3">
        TX is sent by the hub. RX is reported by the station. H is a heartbeat. The CRM shows the
        latest {d.signals.length} lines the hub sent.
      </p>
      <ul className="max-h-[55vh] overflow-auto">
        {rows.map(([at, name, dir, text], i) => (
          <li
            key={i}
            className="grid grid-cols-[105px_64px_48px_1fr] gap-2.5 border-b border-[#eee] py-[9px] font-mono-code text-[13px] leading-relaxed [overflow-wrap:anywhere] max-md:grid-cols-[1fr_60px_42px] max-md:gap-0.5"
          >
            <time>{clock(at)}</time>
            <strong>{name}</strong>
            <b className={dir.toLowerCase() === "tx" ? "text-[#6444b6]" : "text-[#146041]"}>{dir}</b>
            <span className="max-md:col-span-full">{text}</span>
          </li>
        ))}
        {!rows.length && <li className="py-[9px]">No matching signals in the recent buffer.</li>}
      </ul>
    </section>
  );
}

/* --------------------------------- firmware --------------------------------- */

function Firmware({ d }: { d: LaptopDashboard }) {
  const keys = Object.keys(FIRMWARE).filter((k) => k in d.builds).concat(
    Object.keys(d.builds).filter((k) => !(k in FIRMWARE)),
  );
  const running = keys.some((k) => ["Compiling", "Uploading"].includes(d.builds[k]?.status ?? ""));
  return (
    <>
      <section className={SECTION}>
        <h2 className={H2}>Station firmware</h2>
        <p>
          Sketch previews, compile checks and uploads run on the hub laptop. This page shows the
          latest results the laptop reported.
        </p>
        <small className={MUTED}>
          NodeMCU check packages use the example configuration. Uploads use the private local
          configuration.
        </small>
        {running && (
          <p className="mt-3 font-semibold text-[#493980]">
            Firmware job running. Keep the board connected and equipment isolated.
          </p>
        )}
      </section>
      <div className="my-4 grid gap-4 [grid-template-columns:repeat(auto-fit,minmax(min(100%,270px),1fr))]">
        {keys.map((k) => {
          const job = d.builds[k] ?? {};
          return (
            <article key={k} className={`${ARTICLE} p-[22px]`}>
              <h2 className="mb-1 text-lg font-semibold">{FIRMWARE[k]?.[0] ?? k}</h2>
              <small className={MUTED}>{FIRMWARE[k]?.[1] ?? ""}</small>
              <div className="my-3.5 text-[21px] font-semibold tracking-[-0.5px]">
                {job.status ?? "Unknown"}
              </div>
              <p className="my-2 text-[#646473]">
                {job.binary
                  ? `${stamp(job.at)} · SHA-256 ${job.binary.slice(0, 16)}…`
                  : (job.reason ?? "")}
              </p>
            </article>
          );
        })}
        {!keys.length && (
          <article className={ARTICLE}>
            <p className="m-0">No compile results reported. Compile checks run in USB monitor mode.</p>
          </article>
        )}
      </div>
    </>
  );
}

/* ---------------------------------- health ---------------------------------- */

function Health({ d }: { d: LaptopDashboard }) {
  const [filter, setFilter] = useState("");
  const checks = new Map(
    d.components
      .filter((c) => !c.station && (!filter || c.status === filter))
      .map((c) => [c.name, c]),
  );
  const groups = Object.entries(HEALTH_GROUPS)
    .map(([title, names]) => [title, names.flatMap((n) => (checks.has(n) ? [checks.get(n)!] : []))] as const)
    .filter(([, list]) => list.length);
  return (
    <>
      <div className="flex flex-wrap items-center gap-[9px]">
        <select aria-label="Filter health checks" className={`${SELECT} ml-auto`} value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option>Fault</option>
          <option>Offline</option>
          <option>Warning</option>
          <option>Unknown</option>
          <option>Healthy</option>
        </select>
      </div>
      {groups.map(([title, list]) => (
        <div key={title}>
          <h2 className="mb-2.5 mt-[18px] text-lg font-semibold">{title}</h2>
          <div className="my-3.5 grid gap-3 [grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr))]">
            {list.map((c) => (
              <article key={c.name} className={ARTICLE}>
                <div className="flex flex-wrap items-center gap-[9px]">
                  <strong>{c.name}</strong>
                  <Tag status={c.status} className="ml-auto" />
                </div>
                <p className="my-[9px]">{c.detail}</p>
                <small className={MUTED}>{c.at ? `Last report ${clock(c.at)}` : "No sample"}</small>
                {(c.name === "CPU" || c.name === "RAM") && (
                  <CompactTrend values={d.samples.map((x) => (typeof x[c.name] === "number" ? (x[c.name] as number) : null))} />
                )}
              </article>
            ))}
          </div>
        </div>
      ))}
      {!groups.length && <p className="mt-4">No matching checks</p>}
    </>
  );
}

function CompactTrend({ values }: { values: (number | null)[] }) {
  const valid = values.filter((v): v is number => Number.isFinite(v));
  if (!valid.length) return <p className="my-2">Awaiting readings</p>;
  const lo = Math.min(...valid);
  const hi = Math.max(...valid);
  let d = "";
  let pen = false;
  values.forEach((v, i) => {
    if (v == null || !Number.isFinite(v)) {
      pen = false;
      return;
    }
    const x = 3 + (234 * i) / Math.max(1, values.length - 1);
    const y = hi === lo ? 40 : 74 - (68 * (v - lo)) / (hi - lo);
    d += `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)} l.1 0 `;
    pen = true;
  });
  return (
    <>
      <svg
        viewBox="0 0 240 80"
        className="mt-2 h-[85px] w-full bg-[linear-gradient(transparent_96%,#e5ece9_96%)] bg-[length:100%_25%]"
        aria-hidden="true"
      >
        <path d={d} fill="none" stroke="#257de0" strokeWidth={3} strokeLinecap="round" />
      </svg>
      <small className={`block ${MUTED}`}>
        Range {lo} – {hi} · {valid.length} samples
      </small>
    </>
  );
}

/* --------------------------------- activity --------------------------------- */

function Activity({ d }: { d: LaptopDashboard }) {
  return (
    <div className={GRID}>
      <section className={SECTION}>
        <h2 className={H2}>Activity</h2>
        <ul className="max-h-[275px] overflow-auto">
          {d.events.map(([t, action, detail], i) => (
            <li key={i} className="border-b border-[#eee] py-[9px]">
              {clock(t)} · {action} · {detail}
            </li>
          ))}
          {!d.events.length && <li className="py-[9px]">No activity this session</li>}
        </ul>
      </section>
      <section className={SECTION}>
        <h2 className={H2}>Grade history</h2>
        <ul className="max-h-[275px] overflow-auto">
          {[...d.rows].reverse().map((r, i) => (
            <li key={i} className="border-b border-[#eee] py-[9px]">
              {r.time} · {r.entered} → {r.jar} · {r.confirmed ? "Board reported" : "Unconfirmed"}
            </li>
          ))}
          {d.disconnected &&
            [...d.manualNtu].reverse().map((r) => (
              <li key={r.at} className="border-b border-[#eee] py-[9px]">
                {stamp(r.at)} · {r.ntu} NTU (lab){r.batch ? ` · ${r.batch}` : ""}
              </li>
            ))}
          {!d.rows.length && !(d.disconnected && d.manualNtu.length) && (
            <li className="py-[9px]">No readings this session</li>
          )}
        </ul>
      </section>
    </div>
  );
}

/* ----------------------------------- view ----------------------------------- */

export function LaptopDashboardView({
  d,
  page,
  stale,
  updated,
}: {
  d: LaptopDashboard;
  page: number;
  stale: boolean;
  updated: string;
}) {
  return (
    <div className={stale ? "[&_dl]:opacity-60" : ""}>
      <Summary d={d} stale={stale} updated={updated} />
      <div className="mt-3.5">
        {page === 0 && <Overview d={d} />}
        {page >= 1 && page <= 3 && <Station d={d} index={(page - 1) as 0 | 1 | 2} />}
        {page === 4 && <Signals d={d} />}
        {page === 5 && <Firmware d={d} />}
        {page === 6 && <Health d={d} />}
        {page === 7 && <Activity d={d} />}
      </div>
    </div>
  );
}
