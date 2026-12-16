"use client";

import Link from "next/link";
import { useState } from "react";
import { ArrowUpRight, BarChart3, ChevronLeft, ChevronRight, MoreHorizontal, QrCode, ShieldCheck } from "lucide-react";
import { ProductArt } from "./Illustrations";

/* ------------------------------------------------------------ feature list */

const FEATURES = [
  {
    title: "Water recovery, graded",
    body: "Every litre drained from the dewatering bag is graded A, B or C and logged against its batch. Grade A goes back to plant washing, Grade B to dust control and curing, Grade C is filtered again.",
    icon: BarChart3,
  },
  {
    title: "Quality release gate",
    body: "Blocks move Pressed → Curing → Awaiting test → Released. Only a recorded compression-test pass releases a lot, and a failed lot is held for good. The database itself refuses to dispatch anything else.",
    icon: ShieldCheck,
  },
  {
    title: "QR block passports",
    body: "Each dispatch slip carries a QR code. Buyers scan it to see the lot's batch, water recovered, strength result and tamper-evident stage history, without signing in.",
    icon: QrCode,
  },
];

const BARS = [
  { d: "Mon", v: 44 },
  { d: "Tue", v: 36 },
  { d: "Wed", v: 70 },
  { d: "Thu", v: 36 },
  { d: "Fri", v: 100 },
  { d: "Sat", v: 39 },
  { d: "Sun", v: 68 },
];

export function FeatureTabs() {
  const [active, setActive] = useState(1);
  return (
    <div className="grid grid-cols-1 gap-3 rounded-[28px] border border-white bg-white/80 p-3 shadow-[0_30px_80px_rgba(60,40,110,0.08)] lg:grid-cols-2">
      <ol className="flex flex-col justify-center gap-2 p-2 sm:p-4">
        {FEATURES.map((f, i) => {
          const on = i === active;
          const Icon = f.icon;
          return (
            <li key={f.title}>
              <button
                type="button"
                onClick={() => setActive(i)}
                aria-expanded={on}
                className={`w-full rounded-[22px] px-5 py-5 text-left transition-all duration-300 sm:px-6 ${
                  on ? "bg-[#1b1b1f] text-white shadow-[0_18px_40px_rgba(20,20,30,0.25)]" : "hover:bg-[#f4f2f7]"
                }`}
              >
                <span className="flex items-center gap-3">
                  {on ? (
                    <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/10 ring-1 ring-white/20">
                      <Icon className="h-4 w-4" strokeWidth={1.75} />
                    </span>
                  ) : (
                    <span className="text-lg text-[#b0aeba] tabular">0{i + 1}</span>
                  )}
                  <span className={`text-lg ${on ? "text-[1.35rem]" : ""}`}>{f.title}</span>
                </span>
                <span className={`mt-3 block text-sm leading-relaxed ${on ? "text-white/75" : "text-[#6b6b78]"}`}>
                  {f.body}
                </span>
              </button>
            </li>
          );
        })}
      </ol>

      <div className="relative overflow-hidden rounded-[22px] bg-[radial-gradient(120%_90%_at_0%_0%,#f4cfe6_0%,transparent_55%),radial-gradient(120%_100%_at_100%_100%,#b9dcf7_0%,transparent_60%),linear-gradient(135deg,#efe6fb,#e4eefb)] p-6 sm:p-10">
        <div className="mx-auto max-w-sm rounded-[22px] border border-white/80 bg-white/70 p-5 shadow-[0_20px_50px_rgba(80,60,140,0.12)] backdrop-blur">
          <div className="flex items-center justify-between">
            <p className="text-[15px]">Water recovered</p>
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-white">
              <MoreHorizontal className="h-4 w-4 text-[#6b6b78]" />
            </span>
          </div>
          <p className="mt-2 text-[2.4rem] font-medium leading-none tracking-tight">248 L</p>
          <p className="mt-2 flex items-center gap-2 text-xs text-[#6b6b78]">
            <span className="rounded-full bg-[#e3f5ea] px-2 py-0.5 font-medium text-[#1f7a4d]">Grade A + B</span>
            reused this week
            <span className="ml-auto rounded-full border border-[#ebe8f0] bg-white px-2 py-0.5 text-[10px] uppercase tracking-wide">
              Sample
            </span>
          </p>
          <div className="relative mt-5 flex h-40 items-end gap-1.5">
            {BARS.map((b) => (
              <div key={b.d} className="flex h-full flex-1 flex-col items-center justify-end">
                <div
                  className={`relative w-full rounded-[10px] ${
                    b.d === "Fri"
                      ? "bg-gradient-to-b from-[#4c7cf0] to-[#2f5fe0]"
                      : "bg-gradient-to-b from-[#c9d3fb] to-[#dfe4fd]"
                  }`}
                  style={{ height: `${b.v}%` }}
                >
                  {b.d === "Fri" && (
                    <span className="absolute inset-x-0 top-2 text-center text-[9px] font-medium text-white">today</span>
                  )}
                </div>
              </div>
            ))}
            <svg viewBox="0 0 300 100" preserveAspectRatio="none" className="pointer-events-none absolute inset-x-0 bottom-6 h-24 w-full" aria-hidden="true">
              <path d="M0 80 C 30 40, 50 60, 80 70 S 130 90, 160 60 S 200 20, 230 60 S 270 50, 300 40" fill="none" stroke="#e0507f" strokeWidth="1.6" strokeDasharray="5 5" />
            </svg>
          </div>
          <div className="mt-2 grid grid-cols-7 gap-1.5">
            {BARS.map((b) => (
              <span
                key={b.d}
                className={`rounded-full border py-0.5 text-center text-[10px] ${
                  b.d === "Fri" ? "border-[#1b1b22]/20 bg-white font-medium" : "border-[#ebe8f0] text-[#8e8d9a]"
                }`}
              >
                {b.d}
              </span>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

/* ---------------------------------------------------------- product carousel */

const PRODUCTS = [
  {
    kind: "masonry" as const,
    name: "Masonry blocks",
    blurb: "Hollow blocks for walls, tested before release",
    line: "Cement line · -C",
    status: { label: "Released", cls: "bg-[#e3f5ea] text-[#1f7a4d]" },
  },
  {
    kind: "paver" as const,
    name: "Paver blocks",
    blurb: "For yards and walkways, when strength allows",
    line: "Geopolymer line · -G",
    status: { label: "Awaiting test", cls: "bg-[#fdeedd] text-[#b35a14]" },
  },
  {
    kind: "landscape" as const,
    name: "Landscaping blocks",
    blurb: "Garden edging and retaining for site greening",
    line: "Both lines",
    status: { label: "Curing", cls: "bg-[#f3e6fb] text-[#7a3fb0]" },
  },
];

export function ProductCarousel() {
  const [center, setCenter] = useState(1);
  const n = PRODUCTS.length;
  const go = (d: number) => setCenter((c) => (c + d + n) % n);

  return (
    <div>
      <div className="relative h-[560px] w-full overflow-hidden sm:h-[540px]">
        {PRODUCTS.map((p, i) => {
          let pos = i - center;
          if (pos > 1) pos -= n;
          if (pos < -1) pos += n;
          const style =
            pos === 0
              ? "z-20 translate-x-[-50%] rotate-0 scale-100 opacity-100"
              : pos < 0
                ? "z-10 translate-x-[-163%] translate-y-6 -rotate-[5deg] scale-[0.96] opacity-90 max-md:opacity-0"
                : "z-10 translate-x-[63%] translate-y-6 rotate-[5deg] scale-[0.96] opacity-90 max-md:opacity-0";
          return (
            <article
              key={p.name}
              aria-hidden={pos !== 0}
              className={`absolute left-1/2 top-6 w-[min(88vw,440px)] rounded-[26px] border border-white bg-white p-2.5 shadow-[0_24px_60px_rgba(40,30,80,0.12)] transition-all duration-500 ${style}`}
            >
              <div className="relative h-[270px] overflow-hidden rounded-[20px]">
                <ProductArt kind={p.kind} />
                <span className={`absolute left-3 top-3 rounded-full px-3 py-1 text-sm font-medium shadow-sm ${p.status.cls}`}>
                  {p.status.label}
                </span>
              </div>
              <div className="px-3 pb-3 pt-5">
                <h3 className="text-[1.45rem] tracking-tight">{p.name}</h3>
                <p className="mt-1 text-[15px] text-[#7a7a86]">{p.blurb}</p>
                <div className="mt-6 flex items-center justify-between gap-3">
                  <p className="text-[1.15rem] text-[#1b1b22]">
                    {p.line.split(" · ")[0]}
                    <span className="text-[#9a99a6]">{p.line.includes("·") ? ` · ${p.line.split(" · ")[1]}` : ""}</span>
                  </p>
                  <Link
                    href="#passport"
                    tabIndex={pos === 0 ? 0 : -1}
                    className="inline-flex h-11 items-center gap-2 rounded-full bg-[#1b1b1f] px-5 text-sm text-white hover:bg-[#33333b]"
                  >
                    Explore <ArrowUpRight className="h-4 w-4" />
                  </Link>
                </div>
              </div>
            </article>
          );
        })}
      </div>
      <div className="mt-2 flex justify-center gap-4">
        <button type="button" onClick={() => go(-1)} aria-label="Previous product" className="ml-icon-btn h-12 w-12 shadow-sm">
          <ChevronLeft className="h-5 w-5" />
        </button>
        <button type="button" onClick={() => go(1)} aria-label="Next product" className="ml-icon-btn h-12 w-12 shadow-sm">
          <ChevronRight className="h-5 w-5" />
        </button>
      </div>
      <p className="sr-only" aria-live="polite">
        Showing {PRODUCTS[center].name}
      </p>
    </div>
  );
}
