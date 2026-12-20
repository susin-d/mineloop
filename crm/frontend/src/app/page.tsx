// Public landing page (D-59). Layout follows the reference design the team chose;
// all text, illustrations and the logo are MineLoop's own. Public page: describes what
// MineLoop does, never how the dewatering-and-grading method works (patent caution, D-23).
// Numbers inside the small product previews are marked "Sample".

import Link from "next/link";
import { ArrowRight, ChevronRight, MoreHorizontal } from "lucide-react";
import { MineLoopMark } from "@/components/AppShell";
import { AerialSite, BigStack, Globe, HeroScene } from "@/components/landing/Illustrations";
import { FeatureTabs, ProductCarousel } from "@/components/landing/Interactive";

const serif = "font-[family-name:var(--font-serif)] italic font-normal tracking-normal";

function Tag({ children, tone }: { children: React.ReactNode; tone: "green" | "pink" | "white" }) {
  const cls =
    tone === "green"
      ? "bg-[#dff7e3] text-[#1f5130] ring-[#c3ecca]"
      : tone === "pink"
        ? "bg-[#f7dcf6] text-[#5d2a63] ring-[#efc6ee]"
        : "bg-white text-[#3b3b46] ring-[#e4e1ea]";
  return (
    <span className={`inline-flex h-9 items-center rounded-full px-4 text-[12px] font-medium uppercase tracking-wide ring-1 ${cls}`}>
      {children}
    </span>
  );
}

function SampleChip() {
  return (
    <span className="rounded-full bg-white/80 px-1.5 py-px text-[9px] uppercase tracking-wide text-[#6b6b78] ring-1 ring-[#e4e1ea]">
      Sample
    </span>
  );
}

function LandingNav() {
  const link = "whitespace-nowrap px-2 py-1.5 text-[12px] text-white/90 hover:text-white sm:px-3 sm:text-[13px]";
  return (
    <nav
      aria-label="Main"
      className="mx-auto flex h-12 w-fit items-center gap-0.5 rounded-full border border-white/35 bg-white/10 px-2 sm:gap-1 sm:px-4 shadow-[inset_0_1px_0_rgba(255,255,255,0.25)] backdrop-blur-md"
    >
      <a href="#top" className={link}>Home</a>
      <span className="hidden h-1 w-1 rounded-full bg-white/50 sm:block" aria-hidden="true" />
      <a href="#features" className={link}>Features</a>
      <Link href="/" aria-label="MineLoop home" className="mx-1.5 flex h-9 w-9 items-center justify-center rounded-xl bg-white/90 shadow">
        <MineLoopMark className="h-6 w-6" />
      </Link>
      <a href="#passport" className={link}>Passport</a>
      <span className="hidden h-1 w-1 rounded-full bg-white/50 sm:block" aria-hidden="true" />
      <Link href="/dashboard" className={link}>Open Demo</Link>
    </nav>
  );
}

export default function LandingPage() {
  return (
    <div id="top" className="min-h-screen bg-[#f1f1f3] text-[#141418]">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-full focus:bg-white focus:px-4 focus:py-2">
        Skip to content
      </a>

      {/* ------------------------------------------------------------------ hero */}
      <header className="relative overflow-hidden bg-[linear-gradient(180deg,#2a6fd3_0%,#4b8ee0_28%,#8fbdeb_52%,#dfe7f1_74%,#f1f1f3_100%)]">
        <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(70%_40%_at_50%_0%,rgba(255,255,255,0.18),transparent)]" />
        <div className="relative pt-5">
          <LandingNav />
          <div className="mx-auto max-w-5xl px-5 pt-14 text-center text-white sm:pt-16">
            <h1 className="text-[2.6rem] font-normal leading-[1.02] tracking-[-0.03em] sm:text-[4.2rem] lg:text-[5.1rem]">
              Turn settling-pit sludge
              <br />
              into certified <span className={`${serif} text-[1.08em]`}>blocks</span>
            </h1>
            <p className="mx-auto mt-5 max-w-xl text-[15px] text-white/85 sm:text-base">
              MineLoop recovers graded water from M-sand washing sludge, presses the cake into blocks,
              and gives every lot a passport buyers can check.
            </p>
            <Link
              href="/dashboard"
              className="mt-7 inline-flex h-12 items-center rounded-full bg-[#141418] px-7 text-[15px] text-white shadow-[0_10px_30px_rgba(0,0,0,0.25)] hover:bg-[#2a2a31]"
            >
              Open the CRM
            </Link>
          </div>

          <div className="relative mx-auto mt-6 max-w-[1500px]">
            <HeroScene className="block h-auto w-full" />
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-40 bg-gradient-to-b from-transparent to-[#f1f1f3]" />

            {/* floating preview: water split */}
            <div className="absolute left-[6%] top-[2%] hidden w-[230px] rounded-[18px] border border-white/60 bg-white/55 p-3.5 shadow-[0_20px_50px_rgba(20,40,90,0.18)] backdrop-blur-md md:block lg:left-[9%]">
              <div className="flex items-center justify-between text-[11px] text-[#2b2b33]">
                <span>Water split</span>
                <span className="flex items-center gap-1"><SampleChip /><MoreHorizontal className="h-3.5 w-3.5" /></span>
              </div>
              <div className="mt-2 flex items-center gap-3">
                <svg viewBox="0 0 42 42" className="h-24 w-24 -rotate-90" aria-hidden="true">
                  <circle cx="21" cy="21" r="15.9" fill="none" stroke="#257de0" strokeWidth="6" strokeDasharray="62 38" />
                  <circle cx="21" cy="21" r="15.9" fill="none" stroke="#00a888" strokeWidth="6" strokeDasharray="25 75" strokeDashoffset="-63" />
                  <circle cx="21" cy="21" r="15.9" fill="none" stroke="#f47230" strokeWidth="6" strokeDasharray="11 89" strokeDashoffset="-89" />
                </svg>
                <ul className="space-y-1.5 text-[11px]">
                  <li><span className="mr-1 inline-block h-2 w-2 rounded-full bg-[#257de0]" />Grade A <b className="ml-1 font-medium">62%</b></li>
                  <li><span className="mr-1 inline-block h-2 w-2 rounded-full bg-[#00a888]" />Grade B <b className="ml-1 font-medium">25%</b></li>
                  <li><span className="mr-1 inline-block h-2 w-2 rounded-full bg-[#f47230]" />Grade C <b className="ml-1 font-medium">13%</b></li>
                </ul>
              </div>
            </div>

            {/* floating preview: a lot moving through the release gate */}
            <div className="absolute right-[6%] top-[16%] hidden w-[280px] rounded-[18px] border border-white/60 bg-white/55 p-3.5 shadow-[0_20px_50px_rgba(20,40,90,0.18)] backdrop-blur-md md:block lg:right-[9%]">
              <div className="flex items-center justify-between text-[11px] text-[#2b2b33]">
                <span className="font-mono-code">ML-SITE-YYMMDD-01-G</span>
                <SampleChip />
              </div>
              <div className="mt-2.5 flex h-7 gap-[3px]" aria-hidden="true">
                {Array.from({ length: 26 }).map((_, i) => (
                  <span key={i} className={`flex-1 rounded-full ${i < 16 ? "bg-gradient-to-b from-[#6b8ff0] to-[#4a6fe0]" : "bg-white/80"}`} />
                ))}
              </div>
              <div className="mt-2 flex items-center justify-between text-[10px] text-[#4a4a55]">
                <span><span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#4a6fe0]" />Cured</span>
                <span>Awaiting test next</span>
              </div>
            </div>
          </div>
        </div>
      </header>

      <main id="main-content">
        {/* ------------------------------------------------------ insights intro */}
        <section id="features" className="mx-auto max-w-[1200px] px-5 pt-10 sm:pt-16">
          <div className="flex gap-2">
            <Tag tone="green">Traceability</Tag>
            <Tag tone="pink">Offline-first</Tag>
          </div>
          <div className="mt-6 grid grid-cols-1 items-end gap-6 md:grid-cols-2">
            <h2 className="text-[2.4rem] font-normal leading-[1.05] tracking-[-0.025em] sm:text-[3.4rem]">
              Data-backed
              <br />
              sludge <span className={`${serif} text-[1.06em]`}>traceability</span>
            </h2>
            <p className="max-w-md text-[15px] leading-relaxed text-[#5b5b66] md:justify-self-end">
              One record from the settling pit to the buyer&apos;s yard. The site hub logs each batch
              and its water, the CRM holds every lot to a tested release, and each slip carries a QR
              passport anyone can verify.
            </p>
          </div>
          <div className="mt-10">
            <FeatureTabs />
          </div>
        </section>

        {/* -------------------------------------------------------- products */}
        <section id="products" className="pt-24 sm:pt-32">
          <div className="mx-auto max-w-3xl px-5 text-center">
            <h2 className="text-[2.4rem] font-normal leading-[1.05] tracking-[-0.025em] sm:text-[3.6rem]">
              Blocks made from
              <br />
              <span className={`${serif} text-[1.08em]`}>recovered sludge</span>
            </h2>
            <p className="mx-auto mt-5 max-w-lg text-[17px] leading-relaxed text-[#5b5b66]">
              Each product is graded by its own strength test and released lot by lot, never by
              promise.
            </p>
          </div>
          <div className="mt-6">
            <ProductCarousel />
          </div>
        </section>

        {/* ---------------------------------------------------- close the loop */}
        <section id="passport" className="mx-auto max-w-[1200px] px-5 pt-24 sm:pt-32">
          <div className="relative overflow-hidden rounded-[30px] border border-white bg-[linear-gradient(180deg,#cfe5fb_0%,#dcdcf6_55%,#ece6f7_100%)] px-4 pb-4 pt-14 shadow-[0_30px_80px_rgba(60,40,110,0.1)] sm:px-5 sm:pt-20">
            <div className="relative mx-auto max-w-4xl text-center">
              <p className="relative z-0 text-[3rem] font-medium leading-none tracking-[-0.04em] sm:text-[5.6rem]">
                Close the Loop on
              </p>
              <div className="relative z-0 mt-2 flex items-end justify-between px-2 sm:px-6">
                <span className={`${serif} text-[3.4rem] leading-none text-[#2a5de8] sm:text-[6.2rem]`}>every</span>
                <span className="text-[3rem] font-medium leading-none tracking-[-0.04em] sm:text-[5.6rem]">Batch</span>
              </div>
              <BigStack className="pointer-events-none absolute left-1/2 top-[48%] z-10 hidden w-[64%] -translate-x-1/2 sm:block" />
              <BigStack className="mx-auto mt-6 block w-full sm:hidden" />
            </div>
            <div className="relative z-20 mt-10 grid grid-cols-1 gap-3 sm:mt-16 md:grid-cols-3">
              {[
                { t: "Graded water", b: "Litres per grade for every batch, so reuse is counted, not guessed.", href: "#features" },
                { t: "Tested release", b: "No lot leaves the yard without a recorded strength pass on file.", href: "#features" },
                { t: "Block passport", b: "A QR on every slip opens the lot's history for buyers and inspectors.", href: "/dashboard" },
              ].map((c) => (
                <div key={c.t} className="rounded-[20px] border border-white bg-white/85 p-5 backdrop-blur sm:p-6">
                  <h3 className="text-[1.45rem] tracking-tight">{c.t}</h3>
                  <p className="mt-2 text-sm leading-relaxed text-[#5b5b66]">{c.b}</p>
                  <div className="mt-5 flex items-center justify-between border-t border-[#ebe8f0] pt-4">
                    <span className="text-[15px]">Find more</span>
                    <Link href={c.href} aria-label={`Find more: ${c.t}`} className="flex h-8 w-8 items-center justify-center rounded-full border border-[#e4e1ea] bg-white">
                      <ChevronRight className="h-4 w-4" />
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* ------------------------------------------------------------- bento */}
        <section id="crew" className="mx-auto max-w-[1200px] px-5 pt-24 sm:pt-32">
          <div className="text-center">
            <Tag tone="pink">For every site</Tag>
            <h2 className="mt-6 text-[2.4rem] font-normal leading-[1.05] tracking-[-0.025em] sm:text-[3.6rem]">
              Offline-first, every stage,
              <br />
              <span className={`${serif} text-[1.08em]`}>every buyer</span>
            </h2>
            <p className="mx-auto mt-5 max-w-2xl text-[17px] leading-relaxed text-[#5b5b66]">
              Quarries lose signal. The site hub keeps working, holds every record and sends buyer
              updates by SMS, then syncs with the CRM when the network is back.
            </p>
          </div>

          <div className="mt-14 grid grid-cols-1 gap-4 md:grid-cols-3">
            {/* unified dashboard */}
            <article className="relative overflow-hidden rounded-[26px] border border-white bg-[linear-gradient(160deg,#ffffff_45%,#fdf0f4_100%)] p-7 shadow-sm">
              <h3 className="text-[1.6rem] tracking-tight">One dashboard</h3>
              <p className="mt-2 text-sm leading-relaxed text-[#5b5b66]">
                Batches, water, lots, tests and orders for each site in one place.
              </p>
              <div className="mt-6 rounded-[18px] border border-[#f0edf3] bg-white p-4 shadow-[0_12px_30px_rgba(60,40,110,0.06)]">
                <div className="flex items-center justify-between text-[12px]">
                  <span>Water trend</span>
                  <SampleChip />
                </div>
                <svg viewBox="0 0 240 90" className="mt-2 h-24 w-full" aria-hidden="true">
                  <defs>
                    <pattern id="lp-hatch" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
                      <line x1="0" y1="0" x2="0" y2="5" stroke="#e06aa0" strokeWidth="2.2" />
                    </pattern>
                  </defs>
                  <path d="M5 60 L45 45 L85 52 L120 20 L160 40 L200 30 L235 45 L235 70 L200 62 L160 70 L120 50 L85 75 L45 66 L5 80Z" fill="url(#lp-hatch)" opacity="0.8" />
                  <line x1="120" y1="12" x2="120" y2="86" stroke="#1b1b22" strokeDasharray="3 3" />
                  {[[5, 60], [45, 45], [85, 52], [120, 20], [160, 40], [200, 30], [235, 45]].map(([x, y]) => (
                    <circle key={x} cx={x} cy={y} r="2.5" fill="#1b1b22" />
                  ))}
                </svg>
              </div>
            </article>

            {/* the crew */}
            <article className="relative overflow-hidden rounded-[26px] bg-[linear-gradient(160deg,#2b2b31,#17171c)] p-7 text-white shadow-[0_24px_60px_rgba(20,20,30,0.25)]">
              <h3 className="text-[1.6rem] tracking-tight">Built for the crew</h3>
              <p className="mt-2 text-sm leading-relaxed text-white/70">
                Operators, the QA lab and dispatch each see their own steps, with voice and photo
                entry on site phones.
              </p>
              <div className="relative mx-auto mt-4 h-52 w-full max-w-[300px]">
                <Globe className="absolute inset-x-6 top-0 h-56 w-auto" />
                {[
                  { t: "Plant operator", c: "right-2 top-4" },
                  { t: "QA lab", c: "left-0 top-[42%]" },
                  { t: "Dispatch", c: "right-4 bottom-2" },
                ].map((p) => (
                  <span key={p.t} className={`absolute ${p.c} rounded-full border border-white/15 bg-white/10 px-3 py-1 text-[12px] backdrop-blur`}>
                    {p.t}
                  </span>
                ))}
              </div>
            </article>

            {/* tall: circular site */}
            <article className="relative row-span-2 flex min-h-[520px] flex-col overflow-hidden rounded-[26px] border border-white bg-white shadow-sm">
              <div className="relative z-10 px-7 pt-7 text-center">
                <Tag tone="white">Circular</Tag>
                <h3 className="mt-4 text-[1.75rem] leading-tight tracking-tight">
                  Clean water.
                  <br />
                  Stronger blocks.
                </h3>
                <p className="mx-auto mt-3 max-w-xs text-sm leading-relaxed text-[#5b5b66]">
                  Sludge that used to fill pits comes back as reusable water and building material.
                </p>
              </div>
              <div className="relative mt-4 flex-1">
                <div className="absolute inset-x-0 top-0 z-10 h-24 bg-gradient-to-b from-white to-transparent" />
                <AerialSite className="absolute inset-0 h-full w-full" />
                {[
                  { t: "Grade A water", c: "left-[12%] top-[28%]" },
                  { t: "Released", c: "right-[10%] top-[40%]" },
                  { t: "Awaiting test", c: "left-[18%] top-[62%] text-base" },
                ].map((p) => (
                  <span key={p.t} className={`absolute z-20 ${p.c} rounded-full bg-white/90 px-3 py-1 text-[13px] shadow`}>
                    {p.t}
                  </span>
                ))}
              </div>
            </article>

            {/* wide: one pit to a plant */}
            <article className="relative overflow-hidden rounded-[26px] border border-white bg-[radial-gradient(90%_120%_at_0%_100%,#ffe0a8_0%,transparent_60%),radial-gradient(80%_100%_at_100%_0%,#f2c4e6_0%,transparent_60%),linear-gradient(120deg,#fff4e2,#f8dcea)] p-7 shadow-sm md:col-span-2">
              <div className="grid grid-cols-1 gap-6 sm:grid-cols-2">
                <div className="flex flex-col">
                  <h3 className="text-[1.6rem] leading-tight tracking-tight">
                    From one settling pit
                    <br />
                    to a whole plant
                  </h3>
                  <p className="mt-3 text-sm leading-relaxed text-[#5b5b66]">
                    Start on a single bench, then add sites. Each site has its own hub, its own
                    lot codes and its own team, all in one CRM.
                  </p>
                  <Link href="/dashboard" className="mt-6 inline-flex h-11 w-fit items-center gap-2 rounded-full bg-[#141418] px-5 text-sm text-white hover:bg-[#2a2a31] sm:mt-auto">
                    Open the CRM <ArrowRight className="h-4 w-4" />
                  </Link>
                </div>
                <div className="relative h-60">
                  <div className="absolute inset-x-0 top-0 rotate-[5deg] rounded-[18px] border border-white bg-white/80 p-4 shadow-[0_16px_40px_rgba(120,60,90,0.15)] backdrop-blur">
                    <div className="flex items-center justify-between text-[11px]">
                      <span className="font-mono-code">ML-SITE-YYMMDD-02-C</span>
                      <span className="flex items-center gap-1.5"><span className="rounded-full bg-[#fdeedd] px-1.5 text-[10px] text-[#b35a14]">Curing</span><SampleChip /></span>
                    </div>
                    <div className="mt-3 flex h-7 gap-[3px]" aria-hidden="true">
                      {Array.from({ length: 24 }).map((_, i) => (
                        <span key={i} className={`flex-1 rounded-full ${i < 19 ? "bg-gradient-to-b from-[#4fd18b] to-[#22b46a]" : "bg-[#eeeef2]"}`} />
                      ))}
                    </div>
                    <p className="mt-2 text-[10px] text-[#6b6b78]">
                      <span className="mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#22b46a]" />Cured
                      <span className="ml-3 mr-1 inline-block h-1.5 w-1.5 rounded-full bg-[#d6d6dd]" />Remaining
                    </p>
                  </div>
                  <div className="absolute inset-x-2 top-36 rotate-[5deg] rounded-[18px] border border-white/70 bg-white/60 p-4 opacity-80 shadow-sm backdrop-blur">
                    <div className="flex items-center justify-between text-[11px] text-[#6b6b78]">
                      <span className="font-mono-code">ML-SITE-YYMMDD-03-G</span>
                      <span>Pressed</span>
                    </div>
                    <div className="mt-3 flex h-6 gap-[3px]" aria-hidden="true">
                      {Array.from({ length: 24 }).map((_, i) => (
                        <span key={i} className={`flex-1 rounded-full ${i < 9 ? "bg-gradient-to-b from-[#8aa6f3] to-[#5b7fe8]" : "bg-[#eeeef2]"}`} />
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            </article>
          </div>
        </section>
      </main>

      {/* ---------------------------------------------------------------- footer */}
      <footer className="mx-auto max-w-[1200px] px-5 pb-10 pt-24">
        <div className="grid grid-cols-2 gap-10 md:grid-cols-4">
          <div className="col-span-2 md:col-span-1">
            <Link href="/" className="flex items-center gap-2">
              <MineLoopMark className="h-8 w-8" />
              <span className="text-[1.6rem] tracking-tight">MineLoop</span>
            </Link>
            <p className="mt-4 max-w-[220px] text-sm leading-relaxed text-[#4a4a55]">
              From settling pit to certified block.
            </p>
          </div>
          {[
            {
              h: "Product",
              l: [
                ["Water grading", "#features"],
                ["Release gate", "#features"],
                ["Block passports", "#passport"],
                ["Products", "#products"],
              ],
            },
            {
              h: "For sites",
              l: [
                ["Offline site hub", "#crew"],
                ["Roles and teams", "#crew"],
                ["Open demo", "/dashboard"],
              ],
            },
            {
              h: "MineLoop",
              l: [
                ["How it works", "#features"],
                ["Back to top", "#top"],
              ],
            },
          ].map((col) => (
            <div key={col.h}>
              <p className="text-[15px] font-medium">{col.h}</p>
              <ul className="mt-4 space-y-3 text-sm text-[#5b5b66]">
                {col.l.map(([t, href]) => (
                  <li key={t}>
                    <Link href={href} className="hover:text-[#141418]">{t}</Link>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
        <div className="mt-14 flex flex-col gap-2 border-t border-[#e2e1e6] pt-6 text-xs text-[#8a8a95] sm:flex-row sm:justify-between">
          <span>Figures in the small previews are sample data, not measurements.</span>
          <span>© 2026 MineLoop</span>
        </div>
      </footer>
    </div>
  );
}
