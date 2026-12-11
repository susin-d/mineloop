import Link from "next/link";
import {
  ArrowRight,
  CheckCircle2,
  Droplets,
  Lock,
  QrCode,
  Radio,
  ShieldCheck,
  ShieldX,
} from "lucide-react";
import { PublicNav } from "@/components/PublicNav";
import { ReleaseGateBadge } from "@/components/ReleaseGateBadge";

const GATE_STAGES = [
  { stage: "Pressed" as const, note: "Lot code generated with binder suffix (-C / -G)" },
  { stage: "Curing" as const, note: "Shade curing logged with recovered Grade B water" },
  { stage: "PendingTest" as const, note: "Locked from dispatch until lab compression result" },
  { stage: "Released" as const, note: "Pass recorded; product class assigned by strength" },
  { stage: "Held" as const, note: "Fail recorded; permanently blocked from orders" },
  { stage: "Dispatched" as const, note: "QR slip printed; WhatsApp and GSM SMS sent" },
];

export default function LandingPage() {
  return (
    <div className="min-h-screen bg-[#f6f5f1] text-[#181a18]">
      <PublicNav />

      <main id="main-content">
        {/* Screen 1: Hero — category-first H1, one architectural fact, live HTML product UI */}
        <section className="flex min-h-[calc(100svh-64px)] items-center py-10 sm:py-14 lg:py-16">
          <div className="ml-wrap">
            <div className="grid grid-cols-1 items-center gap-10 lg:grid-cols-12 lg:gap-12">
              <div className="ml-enter space-y-6 lg:col-span-6">
                <p className="font-mono-code text-xs font-semibold uppercase tracking-widest text-[#1f5c4d]">
                  6 gated stages · 3 water grades · offline GSM fallback
                </p>
                <h1 className="ml-h1 text-[#181a18]">
                  Traceability CRM for M-sand washing plants
                </h1>
                <p className="max-w-xl text-base leading-relaxed text-[#4f544e] sm:text-lg">
                  Track settling-pit sludge from dewatering to compression-tested blocks. Enforce a
                  database-level Quality Release Gate and issue public QR Block Passports buyers
                  verify without logging in.
                </p>
                <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
                  <Link href="/signup" className="ml-btn-primary">
                    Start quarry workspace
                    <ArrowRight className="h-4 w-4" />
                  </Link>
                  <Link href="/login" className="ml-btn-secondary">
                    Sign in
                  </Link>
                </div>
              </div>

              {/* Live HTML app-frame showing the actual MineLoop CRM release gate UI */}
              <div className="ml-enter lg:col-span-6">
                <div className="overflow-hidden rounded-xl border border-[#cfc9bc] bg-white shadow-sm">
                  <div className="flex items-center justify-between border-b border-[#dad6cc] bg-[#eeece5] px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full bg-[#b43b2b]" />
                      <span className="h-2.5 w-2.5 rounded-full bg-[#b36b14]" />
                      <span className="h-2.5 w-2.5 rounded-full bg-[#1f6b48]" />
                    </div>
                    <span className="font-mono-code text-xs font-medium text-[#5a5f59]">
                      mineloop-crm / blocks / release-gate
                    </span>
                    <span className="rounded bg-[#e5f4ec] px-2 py-0.5 font-mono-code text-[11px] font-semibold text-[#175438]">
                      SHA-256 Active
                    </span>
                  </div>

                  <div className="space-y-4 p-4 sm:p-5">
                    <div className="grid grid-cols-3 gap-2.5 text-left">
                      <div className="rounded-lg border border-[#dad6cc] bg-[#f6f5f1] p-3">
                        <p className="text-[11px] font-semibold text-[#0e6f78]">Grade A Water</p>
                        <p className="font-mono-code mt-1 text-base font-bold">Plant Wash</p>
                      </div>
                      <div className="rounded-lg border border-[#dad6cc] bg-[#f6f5f1] p-3">
                        <p className="text-[11px] font-semibold text-[#b36b14]">Grade B Water</p>
                        <p className="font-mono-code mt-1 text-base font-bold">Block Curing</p>
                      </div>
                      <div className="rounded-lg border border-[#dad6cc] bg-[#f6f5f1] p-3">
                        <p className="text-[11px] font-semibold text-[#b43b2b]">Grade C Fail-Safe</p>
                        <p className="font-mono-code mt-1 text-base font-bold">Recirculate</p>
                      </div>
                    </div>

                    <div className="divide-y divide-[#dad6cc] rounded-lg border border-[#dad6cc]">
                      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-3">
                        <div>
                          <p className="font-mono-code text-xs font-bold text-[#181a18]">
                            ML-SITE-YYMMDD-01-G
                          </p>
                          <p className="text-xs text-[#5a5f59]">
                            Geopolymer · Paver (IS 15658) · Lab Pass
                          </p>
                        </div>
                        <ReleaseGateBadge status="Released" />
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-3">
                        <div>
                          <p className="font-mono-code text-xs font-bold text-[#181a18]">
                            ML-SITE-YYMMDD-02-C
                          </p>
                          <p className="text-xs text-[#5a5f59]">
                            OPC Cement · Shade curing with Grade B water
                          </p>
                        </div>
                        <ReleaseGateBadge status="PendingTest" />
                      </div>
                      <div className="flex flex-wrap items-center justify-between gap-2 bg-[#fbeae7]/40 px-3.5 py-3">
                        <div>
                          <p className="font-mono-code text-xs font-bold text-[#181a18]">
                            ML-SITE-YYMMDD-03-C
                          </p>
                          <p className="text-xs text-[#962f21]">
                            Compression fail · Permanently blocked from dispatch
                          </p>
                        </div>
                        <ReleaseGateBadge status="Held" />
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Screen 2: Quality Release Gate */}
        <section
          id="release-gate"
          className="border-t border-[#dad6cc] bg-white py-16 sm:py-24"
        >
          <div className="ml-wrap space-y-10">
            <div className="max-w-2xl space-y-3">
              <h2 className="ml-h2 text-[#181a18]">Quality Release Gate blocks untested lots</h2>
              <p className="text-base leading-relaxed text-[#5a5f59]">
                PostgreSQL triggers enforce every state transition. A lot cannot reach dispatch
                without a recorded compression-strength Pass, and Held lots cannot be silently
                re-edited into Released.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {GATE_STAGES.map((item, idx) => (
                <div key={item.stage} className="ml-card p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="font-mono-code text-xs font-bold text-[#5a5f59]">
                      0{idx + 1}
                    </span>
                    <ReleaseGateBadge status={item.stage} />
                  </div>
                  <p className="text-sm leading-relaxed text-[#3f443e]">{item.note}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Screen 3: QR Block Passport */}
        <section id="passport" className="border-t border-[#dad6cc] bg-[#f6f5f1] py-16 sm:py-24">
          <div className="ml-wrap grid grid-cols-1 items-center gap-10 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-6">
              <h2 className="ml-h2 text-[#181a18]">
                QR Block Passports buyers verify without login
              </h2>
              <p className="text-base leading-relaxed text-[#5a5f59]">
                Every dispatch slip carries a unique QR code resolving to a read-only provenance
                page. Buyers inspect parent-batch water recovery, lab strength certification,
                provisional CO₂ estimates, and the full SHA-256 stage hash chain.
              </p>
              <ul className="space-y-2.5 pt-2 text-sm text-[#181a18]">
                <li className="flex items-center gap-2.5">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-[#1f6b48]" />
                  Append-only StageRecords detect any retroactive tampering
                </li>
                <li className="flex items-center gap-2.5">
                  <Droplets className="h-4 w-4 shrink-0 text-[#0e6f78]" />
                  Shows Grade A, B, and C water recovery for the parent sludge batch
                </li>
                <li className="flex items-center gap-2.5">
                  <QrCode className="h-4 w-4 shrink-0 text-[#b36b14]" />
                  Server-rendered for fast mobile scans on quarry cellular networks
                </li>
              </ul>
            </div>

            <div className="lg:col-span-6">
              <div className="mx-auto max-w-md rounded-2xl border border-[#cfc9bc] bg-white p-5 sm:p-6">
                <div className="flex items-center justify-between border-b border-[#dad6cc] pb-3">
                  <span className="font-mono-code text-xs font-bold text-[#1f5c4d]">
                    MINELOOP QR PASSPORT
                  </span>
                  <ReleaseGateBadge status="Dispatched" />
                </div>
                <div className="mt-4 space-y-3">
                  <p className="font-mono-code text-lg font-bold text-[#181a18]">
                    ML-TN01-261208-01-G
                  </p>
                  <div className="flex items-center gap-2 rounded-lg border border-[#a8d8bf] bg-[#e5f4ec] px-3 py-2 text-xs font-semibold text-[#175438]">
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                    SHA-256 Stage Chain Verified (5 records)
                  </div>
                  <div className="grid grid-cols-2 gap-2.5 text-xs">
                    <div className="rounded-lg bg-[#f6f5f1] p-3">
                      <p className="text-[#5a5f59]">Product Line</p>
                      <p className="mt-0.5 font-semibold">Geopolymer (-G)</p>
                    </div>
                    <div className="rounded-lg bg-[#f6f5f1] p-3">
                      <p className="text-[#5a5f59]">Certified Class</p>
                      <p className="mt-0.5 font-semibold">Paver (IS 15658)</p>
                    </div>
                  </div>
                  <p className="font-mono-code truncate text-[11px] text-[#5a5f59]">
                    hash: 9f4c82d1a0b3e7f4...c81e04b2
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Screen 4: Offline Quarry Edge */}
        <section id="edge" className="border-t border-[#dad6cc] bg-white py-16 sm:py-24">
          <div className="ml-wrap space-y-10">
            <div className="max-w-2xl space-y-3">
              <h2 className="ml-h2 text-[#181a18]">
                Raspberry Pi sync built for quarry outages
              </h2>
              <p className="text-base leading-relaxed text-[#5a5f59]">
                Remote M-sand plants lose internet without warning. The Raspberry Pi hub buffers
                telemetry in a local SQLite WAL queue, syncs idempotently when connectivity returns,
                and sends buyer dispatch alerts over a Neoway M590 GSM modem.
              </p>
            </div>

            {/* 3-Lane Hardware-to-Cloud Diagram Card */}
            <div className="ml-card p-6 sm:p-8">
              <div className="grid grid-cols-1 items-center gap-6 lg:grid-cols-3">
                <div className="rounded-lg border border-[#dad6cc] bg-[#f6f5f1] p-5 space-y-2">
                  <div className="flex items-center gap-2 text-[#1f5c4d]">
                    <Radio className="h-5 w-5" />
                    <span className="font-mono-code text-xs font-bold uppercase">Quarry Edge</span>
                  </div>
                  <p className="text-base font-bold">Raspberry Pi + Local SQLite</p>
                  <p className="text-xs leading-relaxed text-[#5a5f59]">
                    Logs load-cell water volumes and turbidity health locally first. Fail-safe locks
                    diverter to Grade C on any sensor fault.
                  </p>
                </div>

                <div className="flex flex-col items-center justify-center gap-3 text-center">
                  <svg
                    viewBox="0 0 220 40"
                    className="h-10 w-full max-w-[220px]"
                    aria-hidden="true"
                  >
                    <line
                      x1="10"
                      y1="14"
                      x2="210"
                      y2="14"
                      stroke="#1f5c4d"
                      strokeWidth="2.5"
                      className="ml-flow-line"
                    />
                    <line
                      x1="210"
                      y1="28"
                      x2="10"
                      y2="28"
                      stroke="#b36b14"
                      strokeWidth="2.5"
                      className="ml-flow-line"
                    />
                  </svg>
                  <p className="font-mono-code text-xs text-[#5a5f59]">
                    Idempotent Telemetry Sync ↑ · GSM SMS Outbox ↓
                  </p>
                </div>

                <div className="rounded-lg border border-[#dad6cc] bg-[#f6f5f1] p-5 space-y-2">
                  <div className="flex items-center gap-2 text-[#181a18]">
                    <Lock className="h-5 w-5" />
                    <span className="font-mono-code text-xs font-bold uppercase">
                      Cloud CRM + Alerts
                    </span>
                  </div>
                  <p className="text-base font-bold">FastAPI + Neon Postgres</p>
                  <p className="text-xs leading-relaxed text-[#5a5f59]">
                    Multi-site RBAC, HttpOnly session security, WhatsApp Cloud API or wa.me links,
                    and GSM 03.38 SMS queued back to the Pi modem.
                  </p>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>

      {/* Combined Closing CTA & Footer */}
      <footer className="border-t border-[#dad6cc] bg-[#181a18] py-16 text-[#f6f5f1]">
        <div className="ml-wrap space-y-12">
          <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
            <div className="max-w-xl space-y-3">
              <h2 className="ml-h2 text-white">Run your quarry on verified batch records</h2>
              <p className="text-sm leading-relaxed text-[#c6c3ba] sm:text-base">
                Create a quarry workspace, register your cement and geopolymer lines, and connect
                your Raspberry Pi hub in minutes.
              </p>
            </div>
            <div className="flex flex-col gap-3 sm:flex-row">
              <Link href="/signup" className="ml-btn-primary">
                Start quarry workspace
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/login"
                className="inline-flex min-h-[44px] items-center justify-center rounded-lg border border-[#4a4f4a] px-5 text-sm font-semibold text-white transition-colors hover:bg-[#2a2e2a]"
              >
                Sign in
              </Link>
            </div>
          </div>

          <div className="flex flex-col justify-between gap-4 border-t border-[#2e322e] pt-6 text-xs text-[#a5a299] sm:flex-row sm:items-center">
            <div className="flex items-center gap-2">
              <ShieldX className="h-4 w-4 text-[#1f6b48]" />
              <span>MineLoop CRM · Closed-Loop M-Sand Sludge Recycling</span>
            </div>
            <div className="flex flex-wrap items-center gap-5">
              <Link href="/login" className="hover:text-white">
                Sign in
              </Link>
              <Link href="/signup" className="hover:text-white">
                Create workspace
              </Link>
              <span>ops@mineloop.example</span>
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
