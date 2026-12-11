import Link from "next/link";
import { ArrowRight, Boxes, Droplets, QrCode, ShieldCheck, Truck } from "lucide-react";
import { AppShell } from "@/components/AppShell";

const MODULES = [
  {
    href: "/batches",
    title: "Dewatering Batches",
    summary:
      "Log pit-sludge intake, capture voice notes and instrument photos, and track Grade A, B, and C water recovery synced from the Raspberry Pi hub.",
    action: "Open batches",
    icon: Droplets,
  },
  {
    href: "/blocks",
    title: "Blocks & Quality Release Gate",
    summary:
      "Press cement and geopolymer lots, record Grade B curing, and enforce compression-strength Pass/Fail gating before any lot can be released.",
    action: "Open release gate",
    icon: Boxes,
  },
  {
    href: "/dispatch",
    title: "Released-Only Dispatch",
    summary:
      "Match Released lots to local buyers, print QR dispatch slips with delivery codes, and send WhatsApp and offline GSM SMS updates.",
    action: "Open dispatch",
    icon: Truck,
  },
];

export default function DashboardPage() {
  return (
    <AppShell>
      <section className="space-y-6 sm:space-y-8">
        <div className="ml-card p-5 sm:p-8">
          <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-2xl space-y-2.5">
              <p className="font-mono-code text-xs font-semibold uppercase tracking-widest text-[#1f5c4d]">
                Quarry Operations Workspace
              </p>
              <h1 className="text-2xl font-bold tracking-tight text-[#181a18] sm:text-3xl">
                Trace every settling-pit sludge batch to a strength-certified block.
              </h1>
              <p className="text-sm leading-relaxed text-[#5a5f59] sm:text-base">
                Dispatch is locked strictly to compression-tested{" "}
                <span className="font-semibold text-[#181a18]">Released</span> lots, backed by an
                append-only SHA-256 audit chain and public QR Block Passports.
              </p>
            </div>
            <div className="flex flex-col gap-2.5 sm:flex-row">
              <Link href="/batches" className="ml-btn-primary">
                Log dewatering batch
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/blocks" className="ml-btn-secondary">
                Review release gate
              </Link>
            </div>
          </div>

          <div className="mt-6 grid grid-cols-1 gap-4 border-t border-[#dad6cc] pt-6 sm:grid-cols-3">
            <div className="flex items-start gap-3">
              <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-[#1f6b48]" />
              <div>
                <p className="text-sm font-semibold text-[#181a18]">Non-bypassable Release Gate</p>
                <p className="text-xs text-[#5a5f59] sm:text-sm">
                  PostgreSQL triggers block untested or Held lots from entering dispatch orders.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <QrCode className="mt-0.5 h-5 w-5 shrink-0 text-[#0e6f78]" />
              <div>
                <p className="text-sm font-semibold text-[#181a18]">Tamper-Evident QR Passports</p>
                <p className="text-xs text-[#5a5f59] sm:text-sm">
                  Every stage transition chains its SHA-256 hash to the previous stage record.
                </p>
              </div>
            </div>
            <div className="flex items-start gap-3">
              <Truck className="mt-0.5 h-5 w-5 shrink-0 text-[#b36b14]" />
              <div>
                <p className="text-sm font-semibold text-[#181a18]">Offline-First Quarry Sync</p>
                <p className="text-xs text-[#5a5f59] sm:text-sm">
                  Raspberry Pi queues telemetry locally and sends fallback buyer SMS via Neoway M590.
                </p>
              </div>
            </div>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {MODULES.map((mod) => {
            const Icon = mod.icon;
            return (
              <Link
                key={mod.href}
                href={mod.href}
                className="ml-card-interactive flex flex-col justify-between p-5 sm:p-6"
              >
                <div className="space-y-3">
                  <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-[#eeece5] text-[#181a18]">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h2 className="text-lg font-bold text-[#181a18]">{mod.title}</h2>
                  <p className="text-sm leading-relaxed text-[#5a5f59]">{mod.summary}</p>
                </div>
                <span className="mt-5 inline-flex items-center gap-1.5 text-sm font-semibold text-[#1f5c4d]">
                  {mod.action}
                  <ArrowRight className="h-4 w-4" />
                </span>
              </Link>
            );
          })}
        </div>
      </section>
    </AppShell>
  );
}
