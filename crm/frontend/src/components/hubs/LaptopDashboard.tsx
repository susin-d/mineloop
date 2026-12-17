"use client";

// The laptop dashboard's data, drawn in CRM style (D-85). Read-only: the CRM shows
// the hub's latest copy and never sends anything back to the hub (D-27).
// Contract: crm/iot/contract/hub_dashboard.schema.json

import type { ComponentStatus, LaptopDashboard } from "@/lib/types";

const STATUS_STYLE: Record<string, string> = {
  Healthy: "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]",
  Recorded: "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]",
  Warning: "border-[#ecd29b] bg-[#fbf3e4] text-[#8a510c]",
  Fault: "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]",
  Offline: "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]",
  Unknown: "border-[#ebe8f0] bg-[#f4f2f7] text-[#6b6b78]",
};

const STATIONS = [
  { key: "Mega", slug: "mega", title: "Station 1 · Dewatering", board: "Mega 2560" },
  { key: "Uno", slug: "uno", title: "Station 2 · Outlet grading", board: "Uno" },
  { key: "Pit", slug: "pit", title: "Station 3 · Feed pump", board: "NodeMCU" },
] as const;

const FIRMWARE: Record<string, string> = {
  mega: "Station 1 · Mega 2560",
  uno: "Station 2 · Uno",
  nodemcu: "Station 3 · NodeMCU pit node",
  unopit: "Station 3 · Uno pit backup",
};

const HEALTH_GROUPS: Record<string, string[]> = {
  Laptop: ["Hub host", "CPU", "RAM", "Storage", "Temperature", "Uptime"],
  GSM: ["GSM modem", "SIM status", "Signal strength", "Network registration"],
};

const clock = (t?: number | null) =>
  t ? new Date(t * 1000).toLocaleTimeString() : "—";
const stamp = (t?: number | null) =>
  t ? new Date(t * 1000).toLocaleString() : "—";
const unit = (v: unknown, suffix: string) =>
  v == null || v === "" ? null : `${v} ${suffix}`;
const flag = (v: boolean | null | undefined, on: string, off: string) =>
  v == null ? null : v ? on : off;

function Badge({ status }: { status: string }) {
  return (
    <span
      className={`shrink-0 rounded-full border px-2 py-0.5 text-xs font-semibold ${STATUS_STYLE[status] ?? STATUS_STYLE.Unknown}`}
    >
      {status}
    </span>
  );
}

function Card({
  title,
  aside,
  children,
}: {
  title: string;
  aside?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <section className="ml-card space-y-3 p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-bold text-[#1b1b22]">{title}</h3>
        {aside && <span className="text-xs text-[#6b6b78]">{aside}</span>}
      </div>
      {children}
    </section>
  );
}

export function Sparkline({
  label,
  values,
  suffix = "",
}: {
  label: string;
  values: (number | null | undefined)[];
  suffix?: string;
}) {
  const valid = values.filter((v): v is number => Number.isFinite(v));
  const last = valid.at(-1);
  if (!valid.length)
    return (
      <div className="rounded-xl border border-[#ebe8f0] p-4">
        <p className="text-sm font-semibold">{label}</p>
        <p className="text-sm text-[#6b6b78]">Awaiting readings</p>
      </div>
    );
  const lo = Math.min(...valid);
  const hi = Math.max(...valid);
  let d = "";
  let pen = false;
  values.forEach((v, i) => {
    if (!Number.isFinite(v)) {
      pen = false;
      return;
    }
    const x = 3 + (234 * i) / Math.max(1, values.length - 1);
    const y = hi === lo ? 40 : 74 - (68 * ((v as number) - lo)) / (hi - lo);
    d += `${pen ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)} `;
    pen = true;
  });
  return (
    <div className="rounded-xl border border-[#ebe8f0] p-4">
      <div className="flex items-baseline justify-between gap-2">
        <p className="text-sm font-semibold">{label}</p>
        <p className="text-lg font-bold text-[#1b1b22]">
          {last}
          {suffix && <span className="ml-1 text-xs text-[#6b6b78]">{suffix}</span>}
        </p>
      </div>
      <svg
        viewBox="0 0 240 80"
        className="mt-2 h-20 w-full"
        role="img"
        aria-label={`${label} trend`}
      >
        <path
          d={d}
          fill="none"
          stroke="#257de0"
          strokeWidth={3}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <p className="text-xs text-[#6b6b78]">
        Range {lo} – {hi} · {valid.length} samples
      </p>
    </div>
  );
}

function Readings({ items }: { items: [string, string | null | undefined][] }) {
  return (
    <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2">
      {items.map(([label, value]) => (
        <div
          key={label}
          className="flex items-center justify-between gap-3 rounded-lg border border-[#ebe8f0] px-3 py-2 text-sm"
        >
          <dt className="text-[#6b6b78]">{label}</dt>
          <dd
            className={
              value == null || value === "Unmeasured"
                ? "text-[#9a99a6]"
                : "font-semibold text-[#1b1b22]"
            }
          >
            {value ?? "—"}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function ComponentList({
  items,
}: {
  items: { name: string; status: ComponentStatus | "Recorded"; detail?: string; at?: number | null }[];
}) {
  if (!items.length)
    return <p className="text-sm text-[#6b6b78]">No matching checks.</p>;
  return (
    <ul className="grid grid-cols-1 gap-2 md:grid-cols-2">
      {items.map((c) => (
        <li key={c.name} className="rounded-lg border border-[#ebe8f0] p-3 text-sm">
          <div className="flex items-center justify-between gap-2">
            <strong>{c.name}</strong>
            <Badge status={c.status} />
          </div>
          {c.detail && <p className="mt-1 text-[#3b3b46]">{c.detail}</p>}
          <p className="text-xs text-[#9a99a6]">
            {c.at ? "Last report " + clock(c.at) : "No sample"}
          </p>
        </li>
      ))}
    </ul>
  );
}

function stationSummary(d: LaptopDashboard, key: "Mega" | "Uno" | "Pit") {
  const online = key === "Mega" ? !!d.mega.link : key === "Pit" ? !!d.pit.link : !!d.link;
  const ports = d.ports.filter((p) => p.station === key);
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
        : `${d.pit.board ?? "Pit node"} · Level ${d.pit.level ?? "unknown"}${
            d.pit.stop == null ? "" : d.pit.stop ? " · STOP pressed" : " · STOP released"
          }`;
  return {
    online,
    port:
      ports.map((p) => `${p.port} · ${p.status}`).join(" / ") ||
      (key === "Pit" && !d.disconnected ? "Signed Wi-Fi" : "No USB port"),
    value: online ? value : ports.length ? "No reading" : "Offline",
    detail: online
      ? detail
      : d.disconnected
        ? ports.length
          ? "Waiting for valid station data"
          : "Hardware disconnected"
        : "Waiting for fresh telemetry",
    last: d.reported[key]
      ? `Last report ${clock(d.reported[key])}${d.frames[key] ? " · Frame " + d.frames[key] : ""}`
      : "No report yet",
  };
}

function Summary({ d }: { d: LaptopDashboard }) {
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
  const alarm = [
    d.fault,
    d.ack ? "Acknowledged" : "",
    d.resetPending ? "Reset pending at Mega D4" : "",
    !d.disconnected && !d.commissioned ? "Commissioning required" : "",
  ]
    .filter(Boolean)
    .join(" · ");
  const tone = bad
    ? "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]"
    : warn
      ? "border-[#ecd29b] bg-[#fbf3e4] text-[#8a510c]"
      : "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]";
  return (
    <div className={`rounded-xl border px-5 py-4 ${tone}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <strong className="text-lg">{title}</strong>
        <span className="rounded-full border border-current px-2 py-0.5 text-xs font-semibold">
          {d.disconnected ? "USB monitor" : "Bench · local"}
        </span>
      </div>
      {!d.disconnected && (
        <p className="mt-1 text-sm">
          Pump request {d.pit.cmd ?? "—"} · Relay {d.pit.pump ?? "unknown"} · Grade request{" "}
          {d.target ?? "—"} · Uno report {d.outlet ?? "unknown"}
        </p>
      )}
      {alarm && <p className="mt-1 text-sm font-semibold">{alarm}</p>}
      {d.scanError && <p className="mt-1 text-sm">{d.scanError}</p>}
      <p className="mt-1 text-xs opacity-80">
        Hub update {clock(d.at)} ·{" "}
        {["Healthy", "Warning", "Fault", "Offline", "Unknown"]
          .map((k) => `${count(k)} ${k}`)
          .join(" / ")}
      </p>
    </div>
  );
}

function Ports({ d }: { d: LaptopDashboard }) {
  return (
    <Card title="USB devices" aside={d.scanError || `${d.ports.length} USB serial ports`}>
      {d.ports.length ? (
        <ul className="divide-y divide-[#efedf3] text-sm">
          {d.ports.map((p) => (
            <li key={p.port} className="flex flex-wrap items-center gap-3 py-2">
              <strong className="font-mono-code">{p.port}</strong>
              <span className="text-[#6b6b78]">{p.description}</span>
              <span className="ml-auto rounded-full border border-[#ebe8f0] bg-[#f4f2f7] px-2 py-0.5 text-xs font-semibold">
                {p.station && p.station !== "Ignore" ? `${p.station} · ` : ""}
                {p.status}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <p className="text-sm text-[#6b6b78]">No USB serial devices detected.</p>
      )}
      <p className="text-xs text-[#9a99a6]">Port roles are assigned on the hub laptop.</p>
    </Card>
  );
}

const INVENTORY: Record<string, string[]> = {
  Mega: ["Weighing tray", "TFT display (optional)", "Tare button (optional)"],
  Uno: ["Lab nephelometer", "5 V servo supply", "Servo capacitor", "HW-201 IR sensors (optional)"],
  Pit: [],
};

function Station({ d, index }: { d: LaptopDashboard; index: 0 | 1 | 2 }) {
  const st = STATIONS[index];
  const s = stationSummary(d, st.key);
  const sample = d.disconnected ? d.manualNtu.at(-1) : d.rows.at(-1);
  const manual =
    sample && "ntu" in sample ? sample.ntu : (sample as { entered?: unknown } | undefined)?.entered;
  const items: Record<string, [string, string | null | undefined][]> = {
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
        sample
          ? Number.isFinite(Number(manual))
            ? unit(manual, "NTU")
            : "Unreadable"
          : null,
      ],
      ["Turbidity ADC", unit(d.optical?.adc, "counts")],
      ["Sensor voltage", unit(d.optical?.volts?.toFixed(2), "V")],
      ["IR sensor 1", d.optical?.s1],
      ["IR sensor 2", d.optical?.s2],
      ["IR test grade", d.optical?.grade],
      ["Reported outlet", d.outlet],
    ],
    Pit: [
      [
        "Level probe",
        d.pit.level === "full" ? "Full" : d.pit.level === "ok" ? "Probe dry" : null,
      ],
      ["Stop input", flag(d.pit.stop, "Pressed", "Released")],
      ["Relay output", d.pit.pump?.toUpperCase()],
      ["Pump flow", "Unmeasured"],
    ],
  };
  const parts: { name: string; status: ComponentStatus | "Recorded"; detail?: string; at?: number | null }[] =
    d.components
      .filter((c) => c.station === st.key)
      .map((c) => ({
        ...c,
        status:
          c.name === "Manual reading" && d.disconnected && d.manualNtu.length
            ? ("Recorded" as const)
            : c.status,
      }));
  for (const name of INVENTORY[st.key]) {
    if (name.startsWith("HW-201") && d.optical?.s1) continue;
    parts.push({ name, status: "Unknown", detail: "Not reported by the hub" });
  }
  const metric =
    d.mega.scale?.grams != null ? "grams" : d.mega.scale?.delta != null ? "delta" : "raw";
  const labels = { grams: "Weight (g)", delta: "Change from tare (counts)", raw: "HX711 counts" };
  return (
    <div className="space-y-4">
      <Card title={`${st.title} · ${st.board}`} aside={s.port}>
        <div className="flex flex-wrap items-baseline gap-3">
          <span className="text-2xl font-bold text-[#1b1b22]">{s.value}</span>
          <span className="text-sm text-[#3b3b46]">{s.detail}</span>
        </div>
        <p className="text-xs text-[#9a99a6]">{s.last}</p>
        <h4 className="pt-2 text-sm font-semibold">Sensor readings</h4>
        <Readings items={items[st.key]} />
        <p className="text-xs text-[#9a99a6]">
          — No current reading.{" "}
          {st.key === "Pit"
            ? "A dry reading can also mean an open wire. Relay status does not confirm flow."
            : st.key === "Uno"
              ? "ADC and IR values require their respective test sketches."
              : "Weight requires the calibrated TFT sketch."}
        </p>
      </Card>
      {st.key === "Mega" && (
        <Sparkline
          label={labels[metric]}
          values={d.samples.map((x) =>
            metric === "raw" ? (x.raw ?? null) : (x.scale?.[metric] ?? null),
          )}
        />
      )}
      {st.key === "Uno" && <Grading d={d} />}
      <Card title="Station components" aside={`Hub update · ${clock(d.at)}`}>
        <ComponentList items={parts} />
        <p className="text-xs text-[#9a99a6]">
          Unknown means the hub cannot verify this component. Offline means reports have
          stopped or haven’t arrived.
        </p>
      </Card>
      <SignalTable d={d} station={st.key} title={`${st.key} signals`} />
    </div>
  );
}

function Grading({ d }: { d: LaptopDashboard }) {
  const manual = d.disconnected;
  return (
    <div className="grid gap-4 md:grid-cols-2">
      <Card title={manual ? "Lab readings" : "Graded samples"}>
        <ul className="space-y-1 text-sm">
          {manual
            ? d.manualNtu
                .slice(-5)
                .reverse()
                .map((r) => (
                  <li key={r.at}>
                    {stamp(r.at)} · <strong>{r.ntu} NTU</strong>
                    {r.batch ? ` · ${r.batch}` : ""}
                  </li>
                ))
            : d.rows
                .slice(-5)
                .reverse()
                .map((r, i) => (
                  <li key={i}>
                    {r.time} · <strong>{r.entered} NTU</strong> → {r.jar}
                    {r.confirmed ? " · Board reported" : " · Unconfirmed"}
                  </li>
                ))}
        </ul>
        {(manual ? d.manualNtu : d.rows).length === 0 && (
          <p className="text-sm text-[#6b6b78]">
            {manual ? "No lab readings saved yet." : "No samples graded this session."}
          </p>
        )}
        {manual && (
          <p className="text-xs text-[#9a99a6]">Lab readings are entered and edited on the hub laptop.</p>
        )}
      </Card>
      <Sparkline
        label="Manual NTU"
        suffix="NTU"
        values={
          manual
            ? d.manualNtu.map((r) => r.ntu)
            : d.rows.map((r) =>
                r.entered == null || String(r.entered).trim() === "" ? null : Number(r.entered),
              )
        }
      />
    </div>
  );
}

function SignalTable({
  d,
  station,
  title = "Serial signals",
}: {
  d: LaptopDashboard;
  station?: string;
  title?: string;
}) {
  const rows = d.signals.filter(([, name]) => !station || name === station);
  return (
    <Card title={title} aside={`Latest ${rows.length} from the hub buffer`}>
      {rows.length ? (
        <div className="max-h-96 overflow-auto">
          <table className="w-full text-left text-sm">
            <thead className="sticky top-0 bg-white text-xs text-[#6b6b78]">
              <tr>
                <th className="py-2 pr-3 font-semibold">Time</th>
                <th className="py-2 pr-3 font-semibold">Station</th>
                <th className="py-2 pr-3 font-semibold">Direction</th>
                <th className="py-2 pr-3 font-semibold">Frame</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#efedf3]">
              {rows.map(([at, name, dir, text], i) => (
                <tr key={i}>
                  <td className="py-1.5 pr-3 text-xs">{clock(at)}</td>
                  <td className="py-1.5 pr-3 font-semibold">{name}</td>
                  <td className="py-1.5 pr-3">
                    <span
                      className={`rounded px-1.5 py-0.5 text-xs font-semibold ${dir.toLowerCase() === "in" ? "bg-[#dcebfb] text-[#1b4f8f]" : "bg-[#e9ddfb] text-[#4b2c86]"}`}
                    >
                      {dir}
                    </span>
                  </td>
                  <td className="break-all py-1.5 pr-3 font-mono-code text-xs">{text}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="text-sm text-[#6b6b78]">No matching signals in the recent buffer.</p>
      )}
    </Card>
  );
}

function Firmware({ d }: { d: LaptopDashboard }) {
  const keys = Object.keys(d.builds);
  return (
    <Card title="Station firmware" aside="Compile checks run on the hub laptop">
      {keys.length ? (
        <ul className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {keys.map((k) => {
            const job = d.builds[k] ?? {};
            const status = job.status ?? "Unknown";
            return (
              <li key={k} className="rounded-lg border border-[#ebe8f0] p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <strong>{FIRMWARE[k] ?? k}</strong>
                  <Badge
                    status={
                      status === "Passed" ? "Healthy" : status === "Failed" ? "Fault" : "Unknown"
                    }
                  />
                </div>
                <p className="mt-1">{status}</p>
                <p className="break-all text-xs text-[#6b6b78]">
                  {job.binary
                    ? `${stamp(job.at)} · SHA-256 ${job.binary.slice(0, 16)}…`
                    : (job.reason ?? "")}
                </p>
              </li>
            );
          })}
        </ul>
      ) : (
        <p className="text-sm text-[#6b6b78]">
          No compile results reported. Compile checks are available in USB monitor mode.
        </p>
      )}
    </Card>
  );
}

function Health({ d }: { d: LaptopDashboard }) {
  const checks = new Map(d.components.filter((c) => !c.station).map((c) => [c.name, c]));
  return (
    <div className="space-y-4">
      {Object.entries(HEALTH_GROUPS).map(([group, names]) => {
        const list = names.flatMap((n) => (checks.get(n) ? [checks.get(n)!] : []));
        if (!list.length) return null;
        return (
          <Card key={group} title={group}>
            <ComponentList items={list} />
            {group === "Laptop" && (
              <div className="grid gap-3 md:grid-cols-2">
                {(["CPU", "RAM"] as const).map((m) => (
                  <Sparkline
                    key={m}
                    label={`${m} use`}
                    suffix="%"
                    values={d.samples.map((x) =>
                      typeof x[m] === "number" ? (x[m] as number) : null,
                    )}
                  />
                ))}
              </div>
            )}
          </Card>
        );
      })}
      <Card title="Other checks">
        <ComponentList
          items={d.components.filter(
            (c) => !c.station && !Object.values(HEALTH_GROUPS).flat().includes(c.name),
          )}
        />
      </Card>
    </div>
  );
}

function Activity({ d }: { d: LaptopDashboard }) {
  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <Card title="Hub activity">
        <ul className="divide-y divide-[#efedf3] text-sm">
          {d.events.map(([t, action, detail], i) => (
            <li key={i} className="py-1.5">
              <span className="text-xs text-[#6b6b78]">{clock(t)}</span> ·{" "}
              <strong>{action}</strong> · {detail}
            </li>
          ))}
        </ul>
        {!d.events.length && <p className="text-sm text-[#6b6b78]">No activity this session.</p>}
      </Card>
      <Card title="Readings">
        <ul className="divide-y divide-[#efedf3] text-sm">
          {[...d.rows].reverse().map((r, i) => (
            <li key={i} className="py-1.5">
              {r.time} · {r.entered} → {r.jar} · {r.confirmed ? "Board reported" : "Unconfirmed"}
            </li>
          ))}
          {d.disconnected &&
            [...d.manualNtu].reverse().map((r) => (
              <li key={r.at} className="py-1.5">
                {stamp(r.at)} · {r.ntu} NTU (lab){r.batch ? ` · ${r.batch}` : ""}
              </li>
            ))}
        </ul>
        {!d.rows.length && !(d.disconnected && d.manualNtu.length) && (
          <p className="text-sm text-[#6b6b78]">No readings this session.</p>
        )}
      </Card>
    </div>
  );
}

function Overview({ d, onOpen }: { d: LaptopDashboard; onOpen: (page: number) => void }) {
  return (
    <div className="space-y-4">
      <div className="grid gap-4 md:grid-cols-3">
        {STATIONS.map((st, i) => {
          const s = stationSummary(d, st.key);
          return (
            <button
              key={st.key}
              type="button"
              onClick={() => onOpen(i + 1)}
              className="ml-card p-5 text-left hover:ring-2 hover:ring-[#4d8fe0]"
            >
              <span className="flex items-center justify-between text-xs font-semibold uppercase text-[#3b6fc4]">
                {st.title} <span aria-hidden="true">↗</span>
              </span>
              <small className="mt-1 block text-[#6b6b78]">{s.port}</small>
              <strong className="my-2 block text-xl text-[#1b1b22]">{s.value}</strong>
              <small className="block text-[#3b3b46]">{s.detail}</small>
              <small className="block text-[#9a99a6]">{s.last}</small>
            </button>
          );
        })}
      </div>
      <Ports d={d} />
    </div>
  );
}

export function LaptopDashboardView({
  d,
  page,
  onOpen,
}: {
  d: LaptopDashboard;
  page: number;
  onOpen: (page: number) => void;
}) {
  return (
    <div className="space-y-4">
      <Summary d={d} />
      {page === 0 && <Overview d={d} onOpen={onOpen} />}
      {page >= 1 && page <= 3 && <Station d={d} index={(page - 1) as 0 | 1 | 2} />}
      {page === 4 && <SignalTable d={d} />}
      {page === 5 && <Firmware d={d} />}
      {page === 6 && <Health d={d} />}
      {page === 7 && <Activity d={d} />}
    </div>
  );
}
