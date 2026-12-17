"use client";

// Dashboard charts in plain HTML/SVG (no chart library).
// Colours: grades and lot stages use the validated tokens in globals.css.
// Every chart has a legend or direct labels, a hover tooltip and a screen-reader table.

import { useId, useState } from "react";
import type { BlockStatus, WaterDay } from "@/lib/types";

export const GRADE_COLORS = {
  A: "var(--ml-grade-a)",
  B: "var(--ml-grade-b)",
  C: "var(--ml-grade-c)",
} as const;

export const GRADE_LABEL = {
  A: "Grade A · plant washing",
  B: "Grade B · dust & curing",
  C: "Grade C · re-filter",
} as const;

export const STAGES: { key: BlockStatus; label: string; short: string; color: string }[] = [
  { key: "Pressed", label: "Pressed", short: "Pressed", color: "var(--ml-stage-pressed)" },
  { key: "Curing", label: "Curing", short: "Curing", color: "var(--ml-stage-curing)" },
  { key: "PendingTest", label: "Awaiting test", short: "To test", color: "var(--ml-stage-pending)" },
  { key: "Released", label: "Released", short: "Released", color: "var(--ml-stage-released)" },
  { key: "Dispatched", label: "Dispatched", short: "Sent", color: "var(--ml-stage-dispatched)" },
];

export function fmtL(n: number): string {
  if (n >= 1000) return `${(n / 1000).toLocaleString(undefined, { maximumFractionDigits: 1 })}k L`;
  return `${n.toLocaleString(undefined, { maximumFractionDigits: 1 })} L`;
}

function niceMax(v: number): number {
  if (v <= 0) return 1;
  const exp = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 1.5, 2, 3, 4, 5, 6, 8, 10]) {
    if (m * exp >= v) return m * exp;
  }
  return 10 * exp;
}

const dayTotal = (d: WaterDay) => d.grade_a_litres + d.grade_b_litres + d.grade_c_litres;

/* ------------------------------------------------------------------ KPI minis */

/** Card 1: thin daily columns of reusable water (A + B), today in colour. */
export function MiniDailyBars({ days }: { days: WaterDay[] }) {
  const vals = days.map((d) => d.grade_a_litres + d.grade_b_litres);
  const max = Math.max(...vals, 0);
  return (
    <div className="flex h-[68px] items-end gap-[6px]" aria-hidden="true">
      {days.map((d, i) => {
        const h = max > 0 ? Math.max(4, (vals[i] / max) * 68) : 4;
        const today = i === days.length - 1;
        return (
          <div key={d.date} className="flex flex-1 flex-col items-center gap-1">
            <div
              title={`${d.weekday}: ${fmtL(vals[i])} reusable`}
              className={`w-full max-w-[26px] rounded-t-[6px] ${today ? "" : "ml-hatch"}`}
              style={{
                height: h,
                background: today
                  ? "linear-gradient(180deg, var(--ml-grade-b), var(--ml-grade-a))"
                  : undefined,
              }}
            />
          </div>
        );
      })}
    </div>
  );
}

/** Card 2: pass share as a filled bar over a hatched remainder, with a marker. */
export function PassBar({ pass, fail }: { pass: number; fail: number }) {
  const total = pass + fail;
  const pct = total ? (pass / total) * 100 : 0;
  return (
    <div className="pt-3" aria-hidden="true">
      <div className="relative h-10 w-full overflow-visible rounded-[12px] ml-hatch">
        <div
          className="h-full rounded-[12px]"
          style={{
            width: `${Math.max(pct, total ? 3 : 0)}%`,
            background: "linear-gradient(90deg, #cfe2fb 0%, #8fbcef 100%)",
          }}
        />
        {total > 0 && pct < 100 && (
          <div
            className="absolute top-1/2 h-7 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#1b1b22] ring-2 ring-white"
            style={{ left: `${Math.min(Math.max(pct, 3), 97)}%` }}
          />
        )}
      </div>
    </div>
  );
}

/** Card 3: one hatched step per lot stage, topped with the stage colour. */
export function StageSteps({ counts }: { counts: Record<BlockStatus, number> }) {
  const max = Math.max(...STAGES.map((s) => counts[s.key] ?? 0), 0);
  return (
    <div className="flex h-[68px] items-end gap-[6px]" aria-hidden="true">
      {STAGES.map((s) => {
        const v = counts[s.key] ?? 0;
        const h = max > 0 ? Math.max(10, (v / max) * 64) : 10;
        return (
          <div
            key={s.key}
            title={`${s.label}: ${v}`}
            className="ml-hatch flex-1 rounded-t-[4px]"
            style={{ height: h, borderTop: `4px solid ${s.color}` }}
          />
        );
      })}
    </div>
  );
}

/* ------------------------------------------------------------ Water this week */

const CH = 248; // chart height px
const AXIS = 24; // day-label strip px
const PLOT = (CH - AXIS) * 0.84; // tallest bar px (leaves headroom for selected-bar pill)

export function WaterWeekChart({ days }: { days: WaterDay[] }) {
  const [sel, setSel] = useState(days.length - 1);
  const max = niceMax(Math.max(...days.map(dayTotal), 0));
  const ticks = [0, 0.2, 0.4, 0.6, 0.8, 1].map((f) => f * max);
  const d = days[sel];
  const empty = days.every((x) => dayTotal(x) === 0);
  const tableId = useId();

  return (
    <div>
      <div className="mb-3 flex flex-wrap items-center justify-between gap-x-4 gap-y-2 text-xs text-[#6b6b78]">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-1">
          {(["A", "B", "C"] as const).map((g) => (
            <span key={g} className="inline-flex items-center gap-1.5">
              <span className="h-2.5 w-2.5 rounded-[3px]" style={{ background: GRADE_COLORS[g] }} />
              {GRADE_LABEL[g]}
            </span>
          ))}
        </div>
        {d && !empty && (
          <span
            className="shrink-0 rounded-full bg-[#f4f2f7] px-2.5 py-0.5 text-[11px] text-[#3b3b46] tabular"
            aria-live="polite"
          >
            {d.weekday}: <b className="font-medium">A {fmtL(d.grade_a_litres)}</b> · B{" "}
            {fmtL(d.grade_b_litres)} · C {fmtL(d.grade_c_litres)}
          </span>
        )}
      </div>

      <div className="relative flex gap-3" style={{ height: CH }} aria-describedby={tableId}>
        {/* y axis */}
        <div className="relative w-12 shrink-0 text-right text-[11px] text-[#8e8d9a] tabular">
          {ticks.map((t) => (
            <span
              key={t}
              className="absolute right-0 -translate-y-1/2"
              style={{ bottom: AXIS + (t / max) * PLOT }}
            >
              {fmtL(t)}
            </span>
          ))}
        </div>
        <div className="relative flex-1">
          {ticks.map((t) => (
            <div
              key={t}
              className="absolute inset-x-0 border-t border-dashed border-[#efedf3]"
              style={{ bottom: AXIS + (t / max) * PLOT }}
            />
          ))}
          <div className="absolute inset-x-0 bottom-0 top-0 flex items-end gap-[2.5%] px-1">
            {days.map((x, i) => {
              const total = dayTotal(x);
              const hPx = (total / max) * PLOT;
              const on = i === sel;
              return (
                <button
                  key={x.date}
                  type="button"
                  onMouseEnter={() => setSel(i)}
                  onFocus={() => setSel(i)}
                  onClick={() => setSel(i)}
                  aria-label={`${x.weekday} ${x.date}: Grade A ${fmtL(x.grade_a_litres)}, B ${fmtL(
                    x.grade_b_litres
                  )}, C ${fmtL(x.grade_c_litres)}`}
                  className="group relative flex h-full flex-1 flex-col items-center justify-end pb-6"
                >
                  {on && total > 0 && (
                    <span
                      className="absolute z-10 whitespace-nowrap rounded-full bg-[#7fb0ea] px-2.5 py-1 text-[11px] font-medium text-white shadow tabular"
                      style={{ bottom: AXIS + hPx + 8 }}
                    >
                      {fmtL(total)}
                    </span>
                  )}
                  <div
                    className={`flex w-full max-w-[76px] flex-col-reverse overflow-hidden rounded-t-[14px] transition-all ${
                      on ? "gap-[2px] bg-white" : "ml-hatch"
                    }`}
                    style={{
                      height: Math.max(hPx, 6),
                      boxShadow: on ? "0 0 0 1.5px #a9c9f1" : "inset 0 1.5px 0 #b9d4f5",
                    }}
                  >
                    {on &&
                      (["A", "B", "C"] as const).map((g) => {
                        const v =
                          g === "A" ? x.grade_a_litres : g === "B" ? x.grade_b_litres : x.grade_c_litres;
                        if (v <= 0) return null;
                        return (
                          <div
                            key={g}
                            style={{ flexGrow: v, flexBasis: 0, background: GRADE_COLORS[g] }}
                            className="min-h-[3px]"
                          />
                        );
                      })}
                  </div>
                  <span
                    className={`absolute bottom-0 text-xs ${on ? "font-medium text-[#1b1b22]" : "text-[#8e8d9a]"}`}
                  >
                    {x.weekday}
                  </span>
                </button>
              );
            })}
          </div>
          {empty && (
            <div className="absolute inset-0 flex items-center justify-center pb-6">
              <p className="max-w-xs rounded-2xl bg-white/90 px-4 py-3 text-center text-sm text-[#6b6b78] shadow-sm">
                No litres credited this week yet. They arrive from the site hub (hub step 2) as
                water is drained and graded.
              </p>
            </div>
          )}
        </div>
      </div>

      <table id={tableId} className="sr-only">
        <caption>Water credited per day and grade, litres</caption>
        <thead>
          <tr>
            <th>Day</th>
            <th>Grade A</th>
            <th>Grade B</th>
            <th>Grade C</th>
          </tr>
        </thead>
        <tbody>
          {days.map((x) => (
            <tr key={x.date}>
              <td>{x.date}</td>
              <td>{x.grade_a_litres}</td>
              <td>{x.grade_b_litres}</td>
              <td>{x.grade_c_litres}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/* ------------------------------------------------------------- Lot pipeline */

function arc(cx: number, cy: number, r: number, a0: number, a1: number): string {
  const p = (a: number) => [cx + r * Math.cos(a), cy + r * Math.sin(a)];
  const [x0, y0] = p(a0);
  const [x1, y1] = p(a1);
  const large = a1 - a0 > Math.PI ? 1 : 0;
  return `M ${x0} ${y0} A ${r} ${r} 0 ${large} 1 ${x1} ${y1}`;
}

export function PipelineRing({
  counts,
  centerLabel,
  centerValue,
}: {
  counts: Record<BlockStatus, number>;
  centerLabel: string;
  centerValue: string;
}) {
  const [hover, setHover] = useState<BlockStatus | null>(null);
  const size = 320;
  const r = 118;
  const stroke = 40;
  const c = size / 2;
  const parts = STAGES.map((s) => ({ ...s, v: counts[s.key] ?? 0 })).filter((s) => s.v > 0);
  const total = parts.reduce((n, s) => n + s.v, 0);
  // gap between segments in radians, plus room for the round caps
  const capRad = stroke / 2 / r;
  const gap = parts.length > 1 ? 0.1 : 0; // visible space between segments
  const usable = 2 * Math.PI - gap * parts.length;
  let a = -Math.PI / 2 + gap / 2;
  const shown = hover ? parts.find((p) => p.key === hover) : null;

  return (
    <div className="relative mx-auto aspect-square w-full max-w-[260px]">
      <svg viewBox={`0 0 ${size} ${size}`} className="h-full w-full" role="img"
        aria-label={`Lot pipeline: ${STAGES.map((s) => `${s.label} ${counts[s.key] ?? 0}`).join(", ")}`}>
        <defs>
          <pattern id="ml-ring-hatch" width="7" height="7" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="7" height="7" fill="#f4f3f7" />
            <line x1="0" y1="0" x2="0" y2="7" stroke="#dcd9e4" strokeWidth="2" />
          </pattern>
        </defs>
        {total === 0 && (
          <circle cx={c} cy={c} r={r} fill="none" stroke="url(#ml-ring-hatch)" strokeWidth={stroke} />
        )}
        {parts.map((p) => {
          const sweep = parts.length === 1 ? 2 * Math.PI - 0.0001 : (p.v / total) * usable;
          const a0 = a + (parts.length > 1 ? capRad : 0);
          const a1 = a + sweep - (parts.length > 1 ? capRad : 0);
          a += sweep + gap;
          const dim = hover && hover !== p.key;
          return (
            <path
              key={p.key}
              d={arc(c, c, r, a0, Math.max(a1, a0 + 0.001))}
              fill="none"
              stroke={p.color}
              strokeWidth={hover === p.key ? stroke + 6 : stroke}
              strokeLinecap="round"
              opacity={dim ? 0.35 : 1}
              onMouseEnter={() => setHover(p.key)}
              onMouseLeave={() => setHover(null)}
              style={{ transition: "opacity 150ms, stroke-width 150ms", cursor: "default" }}
            >
              <title>{`${p.label}: ${p.v} lot(s)`}</title>
            </path>
          );
        })}
      </svg>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
        <p className="text-sm text-[#6b6b78]">{shown ? shown.label : centerLabel}</p>
        <p className="text-[2.1rem] font-semibold tracking-tight tabular">
          {shown ? `${shown.v} lot${shown.v === 1 ? "" : "s"}` : centerValue}
        </p>
      </div>
    </div>
  );
}
