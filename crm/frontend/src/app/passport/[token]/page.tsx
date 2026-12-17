import Image from "next/image";
import { CheckCircle2, Droplets, Factory, Leaf, ShieldAlert, ShieldCheck } from "lucide-react";
import type { PublicPassport } from "@/lib/types";
import { ReleaseGateBadge } from "@/components/ReleaseGateBadge";

const API_INTERNAL =
  process.env.API_INTERNAL_URL?.replace(/\/$/, "") ||
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://localhost:8000";

async function fetchPassport(token: string): Promise<PublicPassport | null> {
  try {
    const res = await fetch(`${API_INTERNAL}/api/v1/public/passports/${encodeURIComponent(token)}`, {
      cache: "no-store",
    });
    if (!res.ok) return null;
    return (await res.json()) as PublicPassport;
  } catch {
    return null;
  }
}

export default async function PublicPassportPage({
  params,
}: {
  params: Promise<{ token: string }>;
}) {
  const { token } = await params;
  const passport = await fetchPassport(token);

  if (!passport) {
    return (
      <main id="main-content" className="mx-auto max-w-2xl px-4 py-16">
        <div className="ml-card p-8 text-center space-y-3">
          <ShieldAlert className="mx-auto h-10 w-10 text-[#c4531e]" />
          <h1 className="text-2xl font-bold text-[#1b1b22]">QR Block Passport Not Found</h1>
          <p className="text-sm text-[#6b6b78]">
            No certified block lot matches this QR token. Verify the printed code on the dispatch
            slip or contact the quarry dispatch desk.
          </p>
        </div>
      </main>
    );
  }

  return (
    <main id="main-content" className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
      <header className="mb-6 flex items-center justify-between gap-4 border-b border-[#ebe8f0] pb-4">
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#3b6fc4] font-mono-code text-sm font-bold text-white">
            ML
          </span>
          <div>
            <p className="text-sm font-bold text-[#1b1b22]">MineLoop QR Block Passport</p>
            <p className="text-xs text-[#6b6b78]">Public Read-Only Provenance Record</p>
          </div>
        </div>
        <ReleaseGateBadge status={passport.status} />
      </header>

      <div className="space-y-5">
        {/* Identity & Integrity Banner */}
        <section className="ml-card p-5 sm:p-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
            <div className="space-y-1">
              <p className="text-xs font-semibold uppercase tracking-wider text-[#6b6b78]">
                Lot Code
              </p>
              <h1 className="font-mono-code break-all text-2xl font-bold text-[#1b1b22]">
                {passport.lot_code}
              </h1>
              <p className="text-sm text-[#6b6b78]">
                {passport.site_name} · {passport.site_district} ({passport.site_code})
              </p>
            </div>

            <div
              className={`inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-semibold ${
                passport.chain_verified
                  ? "border-[#a8d8bf] bg-[#e5f4ec] text-[#175438]"
                  : "border-[#e6b6ae] bg-[#fbeae7] text-[#962f21]"
              }`}
            >
              {passport.chain_verified ? (
                <ShieldCheck className="h-4 w-4 shrink-0" />
              ) : (
                <ShieldAlert className="h-4 w-4 shrink-0" />
              )}
              {passport.chain_verified ? "Audit Chain Verified" : "Tamper Warning Detected"}
            </div>
          </div>

          <dl className="mt-5 grid grid-cols-2 gap-4 border-t border-[#ebe8f0] pt-4 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-xs text-[#6b6b78]">Parent Batch</dt>
              <dd className="font-mono-code font-semibold">{passport.batch_code}</dd>
            </div>
            <div>
              <dt className="text-xs text-[#6b6b78]">Product Line</dt>
              <dd className="font-semibold capitalize">
                {passport.binder_type} (-{passport.product_line_code})
              </dd>
            </div>
            <div>
              <dt className="text-xs text-[#6b6b78]">Certified Class</dt>
              <dd className="font-semibold">{passport.product_class || "Pending Lab Test"}</dd>
            </div>
            <div>
              <dt className="text-xs text-[#6b6b78]">Lot Quantity</dt>
              <dd className="font-semibold">{passport.quantity} blocks</dd>
            </div>
          </dl>
        </section>

        {/* Water Recovery Context */}
        <section className="ml-card p-5 sm:p-6">
          <div className="mb-4 flex items-center gap-2">
            <Droplets className="h-5 w-5 text-[#1d63b8]" />
            <h2 className="text-base font-bold text-[#1b1b22]">Closed-Loop Water Recovery</h2>
          </div>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="rounded-lg border border-[#ebe8f0] bg-[#f4f2f7] p-3.5">
              <p className="text-xs font-semibold text-[#1d63b8]">Grade A (Plant Washing)</p>
              <p className="font-mono-code mt-1 text-xl font-bold">
                {Number(passport.water_recovery.grade_a_litres).toFixed(1)} L
              </p>
            </div>
            <div className="rounded-lg border border-[#ebe8f0] bg-[#f4f2f7] p-3.5">
              <p className="text-xs font-semibold text-[#00806a]">Grade B (Curing & Dust)</p>
              <p className="font-mono-code mt-1 text-xl font-bold">
                {Number(passport.water_recovery.grade_b_litres).toFixed(1)} L
              </p>
            </div>
            <div className="rounded-lg border border-[#ebe8f0] bg-[#f4f2f7] p-3.5">
              <p className="text-xs font-semibold text-[#c4531e]">Grade C (Recirculated)</p>
              <p className="font-mono-code mt-1 text-xl font-bold">
                {Number(passport.water_recovery.grade_c_litres).toFixed(1)} L
              </p>
            </div>
          </div>
          <p className="mt-3 flex items-center gap-2 text-xs text-[#6b6b78]">
            <CheckCircle2 className="h-4 w-4 text-[#1f6b48]" />
            {passport.grade_b_curing_confirmed
              ? "Shade curing with recovered Grade B water confirmed."
              : "Grade B curing record pending."}
          </p>
        </section>

        {/* Strength Certification & CO2 Estimate */}
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <section className="ml-card p-5">
            <div className="mb-3 flex items-center gap-2">
              <Factory className="h-5 w-5 text-[#1b1b22]" />
              <h2 className="text-base font-bold text-[#1b1b22]">Strength Verification</h2>
            </div>
            {passport.quality_verification ? (
              <dl className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <dt className="text-[#6b6b78]">Release Gate</dt>
                  <dd className="font-semibold">{passport.quality_verification.outcome}</dd>
                </div>
                {passport.quality_verification.compression_mpa && (
                  <div className="flex justify-between">
                    <dt className="text-[#6b6b78]">Compression Strength</dt>
                    <dd className="font-mono-code font-semibold">
                      {passport.quality_verification.compression_mpa} MPa
                    </dd>
                  </div>
                )}
                {passport.quality_verification.outcome === "Pass" &&
                  /^Cube [0-9]+ \/ [a-f0-9-]{36}$/.test(passport.quality_verification.proof_ref ?? "") && (
                    <div>
                      <dt>Testing machine display</dt>
                      <dd>
                        <Image unoptimized width={1440} height={1080}
                          className="mt-2 h-auto w-full rounded-lg"
                          loading="lazy"
                          src={`${process.env.NEXT_PUBLIC_API_URL || (process.env.NEXT_PUBLIC_API_PROXY === "1" ? "" : "http://localhost:8000")}/api/v1/public/passports/${encodeURIComponent(token)}/display`}
                          alt={`Compression test display, ${passport.quality_verification.compression_mpa} MPa`}
                        />
                      </dd>
                    </div>
                  )}
                {passport.quality_verification.proof_ref && (
                  <div className="flex justify-between">
                    <dt className="text-[#6b6b78]">Lab Proof ID</dt>
                    <dd className="font-mono-code font-semibold">
                      {passport.quality_verification.proof_ref}
                    </dd>
                  </div>
                )}
              </dl>
            ) : (
              <p className="text-sm text-[#6b6b78]">Awaiting laboratory compression test.</p>
            )}
          </section>

          <section className="ml-card p-5">
            <div className="mb-3 flex items-center gap-2">
              <Leaf className="h-5 w-5 text-[#1f6b48]" />
              <h2 className="text-base font-bold text-[#1b1b22]">Estimated CO₂ per Block</h2>
            </div>
            {passport.co2_estimate ? (
              <div className="space-y-2">
                <div className="flex items-baseline gap-2">
                  <span className="font-mono-code text-2xl font-bold text-[#1b1b22]">
                    {Number(passport.co2_estimate.kg_co2_per_block).toFixed(2)} kg
                  </span>
                  <span className="rounded border border-[#e7cfa0] bg-[#fbf3e4] px-2 py-0.5 text-xs font-semibold text-[#8a510c]">
                    {passport.co2_estimate.verification_status}
                  </span>
                </div>
                <p className="text-xs text-[#6b6b78]">{passport.co2_estimate.source_citation}</p>
              </div>
            ) : (
              <p className="text-sm text-[#6b6b78]">
                Emission factor not yet linked to a verified proof for this product line.
              </p>
            )}
          </section>
        </div>

        {/* Tamper-Evident Stage Chain */}
        <section className="ml-card p-5 sm:p-6">
          <h2 className="mb-4 text-base font-bold text-[#1b1b22]">
            Tamper-Evident Stage History (SHA-256)
          </h2>
          <ol className="space-y-3">
            {passport.stage_records.map((rec) => (
              <li
                key={rec.seq_no}
                className="rounded-lg border border-[#ebe8f0] bg-[#f4f2f7] p-3.5 text-sm"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-mono-code text-xs font-bold text-[#6b6b78]">
                      #{rec.seq_no}
                    </span>
                    <ReleaseGateBadge status={rec.stage} />
                  </div>
                  <time className="font-mono-code text-xs text-[#6b6b78]">
                    {new Date(rec.recorded_at).toLocaleString()}
                  </time>
                </div>
                <p className="font-mono-code mt-2 break-all text-[11px] text-[#6b6b78]">
                  SHA-256: {rec.record_hash}
                </p>
              </li>
            ))}
          </ol>
        </section>
      </div>
    </main>
  );
}
