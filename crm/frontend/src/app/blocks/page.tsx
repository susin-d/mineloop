"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ExternalLink, ShieldCheck, ShieldX } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ReleaseGateBadge } from "@/components/ReleaseGateBadge";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import type { BlockLot, ProductClass, Site } from "@/lib/types";

export default function BlocksAndQAPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [blocks, setBlocks] = useState<BlockLot[]>([]);
  const [selectedLot, setSelectedLot] = useState<BlockLot | null>(null);
  const [outcome, setOutcome] = useState<"Pass" | "Fail">("Pass");
  const [productClass, setProductClass] = useState<ProductClass>("Masonry_IS2185");
  const [mpa, setMpa] = useState("");
  const [proofRef, setProofRef] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadSites = () => {
      crmApi
        .listSites()
        .then((list) => {
          setSites(list);
          if (list[0]) setSiteId(list[0].id);
        })
        .catch((err) => setError(err instanceof Error ? err.message : "Connect API to load lots"));
    };
    loadSites();
    return subscribeDemo(loadSites);
  }, []);

  const reloadBlocks = (sid: string) => {
    crmApi
      .listBlocks(sid)
      .then(setBlocks)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load lots"));
  };

  useEffect(() => {
    if (!siteId) return;
    reloadBlocks(siteId);
    return subscribeDemo(() => reloadBlocks(siteId));
  }, [siteId]);

  const handleAdvance = async (lot: BlockLot, target: "Curing" | "PendingTest") => {
    setError(null);
    try {
      await crmApi.advanceBlock(siteId, lot.id, {
        target_stage: target,
        curing_log: target === "Curing" ? { grade_b_water_used: true } : undefined,
      });
      reloadBlocks(siteId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Transition rejected");
    }
  };

  const handleRecordQA = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedLot || !siteId) return;
    setError(null);
    try {
      await crmApi.recordQualityTest(siteId, {
        block_id: selectedLot.id,
        outcome,
        assigned_product_class: outcome === "Pass" ? productClass : null,
        compression_mpa: mpa || null,
        proof_ref: proofRef || null,
      });
      setSelectedLot(null);
      setMpa("");
      setProofRef("");
      reloadBlocks(siteId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Quality test rejected");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1b1b22]">Blocks & Quality Release Gate</h1>
            <p className="text-sm text-[#6b6b78]">
              Lots transition strictly through Pressed → Curing → Pending Test → Released / Held.
            </p>
          </div>
          {sites.length > 0 && (
            <select
              aria-label="Select quarry site"
              value={siteId}
              onChange={(e) => setSiteId(e.target.value)}
              className="min-h-[44px] rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm font-semibold"
            >
              {sites.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.site_code} — {s.name}
                </option>
              ))}
            </select>
          )}
        </div>

        {error && (
          <div className="rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-4 py-3 text-sm text-[#962f21]">
            {error}
          </div>
        )}

        {/* Mobile Card View (< 768px) — zero horizontal scrolling on 320px/390px screens */}
        <div className="space-y-3 md:hidden">
          {blocks.length === 0 ? (
            <div className="ml-card p-5 text-center text-sm text-[#6b6b78]">
              No block lots found for this site.
            </div>
          ) : (
            blocks.map((lot) => (
              <article key={lot.id} className="ml-card space-y-3 p-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono-code text-sm font-bold text-[#1b1b22]">
                      {lot.lot_code}
                    </p>
                    <p className="text-xs text-[#6b6b78]">
                      {lot.quantity} blocks · {lot.product_class || "Unclassified"}
                    </p>
                  </div>
                  <ReleaseGateBadge status={lot.status} />
                </div>
                <div className="flex flex-wrap gap-2 border-t border-[#ebe8f0] pt-3">
                  {lot.status === "Pressed" && (
                    <button
                      type="button"
                      onClick={() => void handleAdvance(lot, "Curing")}
                      className="ml-btn-secondary flex-1 text-xs"
                    >
                      Start Grade B Curing
                    </button>
                  )}
                  {lot.status === "Curing" && (
                    <button
                      type="button"
                      onClick={() => void handleAdvance(lot, "PendingTest")}
                      className="ml-btn-secondary flex-1 text-xs"
                    >
                      Send to Lab Test
                    </button>
                  )}
                  {lot.status === "PendingTest" && (
                    <button
                      type="button"
                      onClick={() => setSelectedLot(lot)}
                      className="ml-btn-primary flex-1 text-xs"
                    >
                      Evaluate Release Gate
                    </button>
                  )}
                  <Link
                    href={`/passport/${lot.qr_token}`}
                    className="ml-btn-secondary text-xs"
                  >
                    Passport
                    <ExternalLink className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </article>
            ))
          )}
        </div>

        {/* Desktop & Tablet Table View (>= 768px) */}
        <div className="ml-card hidden overflow-x-auto md:block">
          <table className="w-full min-w-[640px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-[#ebe8f0] bg-[#f3f1f7]/60 text-xs uppercase tracking-wider text-[#6b6b78]">
                <th className="px-4 py-3 font-semibold">Lot Code</th>
                <th className="px-4 py-3 font-semibold">Qty</th>
                <th className="px-4 py-3 font-semibold">Class</th>
                <th className="px-4 py-3 font-semibold">Gate Status</th>
                <th className="px-4 py-3 font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#ebe8f0]">
              {blocks.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-4 py-6 text-center text-[#6b6b78]">
                    No block lots found for this site.
                  </td>
                </tr>
              ) : (
                blocks.map((lot) => (
                  <tr key={lot.id}>
                    <td className="font-mono-code px-4 py-3.5 font-semibold">{lot.lot_code}</td>
                    <td className="px-4 py-3.5">{lot.quantity}</td>
                    <td className="px-4 py-3.5">{lot.product_class || "—"}</td>
                    <td className="px-4 py-3.5">
                      <ReleaseGateBadge status={lot.status} />
                    </td>
                    <td className="px-4 py-3.5">
                      <div className="flex flex-wrap items-center gap-2">
                        {lot.status === "Pressed" && (
                          <button
                            type="button"
                            onClick={() => void handleAdvance(lot, "Curing")}
                            className="ml-btn-secondary text-xs"
                          >
                            Start Grade B Curing
                          </button>
                        )}
                        {lot.status === "Curing" && (
                          <button
                            type="button"
                            onClick={() => void handleAdvance(lot, "PendingTest")}
                            className="ml-btn-secondary text-xs"
                          >
                            Send to Lab Test
                          </button>
                        )}
                        {lot.status === "PendingTest" && (
                          <button
                            type="button"
                            onClick={() => setSelectedLot(lot)}
                            className="ml-btn-primary text-xs"
                          >
                            Evaluate Release Gate
                          </button>
                        )}
                        <Link
                          href={`/passport/${lot.qr_token}`}
                          className="inline-flex min-h-[44px] items-center gap-1 px-2 text-xs font-semibold text-[#3b6fc4] hover:underline"
                        >
                          Passport
                          <ExternalLink className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {selectedLot && (
          <form onSubmit={handleRecordQA} className="ml-card space-y-4 border-[#3b6fc4] p-6">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-lg font-bold text-[#1b1b22]">
                QA Release Gate — <span className="font-mono-code">{selectedLot.lot_code}</span>
              </h2>
              <button
                type="button"
                onClick={() => setSelectedLot(null)}
                className="ml-btn-secondary text-xs"
              >
                Cancel
              </button>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="mb-1.5 block text-sm font-semibold">Compression Outcome</label>
                <div className="flex gap-2">
                  <button
                    type="button"
                    onClick={() => setOutcome("Pass")}
                    className={`ml-btn-secondary flex-1 ${
                      outcome === "Pass" ? "border-[#1f6b48] bg-[#e5f4ec] text-[#175438]" : ""
                    }`}
                  >
                    <ShieldCheck className="h-4 w-4" />
                    Pass
                  </button>
                  <button
                    type="button"
                    onClick={() => setOutcome("Fail")}
                    className={`ml-btn-secondary flex-1 ${
                      outcome === "Fail" ? "border-[#c4531e] bg-[#fbeae7] text-[#962f21]" : ""
                    }`}
                  >
                    <ShieldX className="h-4 w-4" />
                    Fail (Hold)
                  </button>
                </div>
              </div>

              {outcome === "Pass" && (
                <div>
                  <label htmlFor="qa-class" className="mb-1.5 block text-sm font-semibold">
                    Assigned Product Class (D-11)
                  </label>
                  <select
                    id="qa-class"
                    value={productClass}
                    onChange={(e) => setProductClass(e.target.value as ProductClass)}
                    className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
                  >
                    <option value="Landscaping">Landscaping Block</option>
                    <option value="Masonry_IS2185">Masonry Block (IS 2185-1)</option>
                    <option value="Paver_IS15658">Paver Block (IS 15658)</option>
                  </select>
                </div>
              )}

              <div>
                <label htmlFor="qa-mpa" className="mb-1.5 block text-sm font-semibold">
                  Compression Strength (MPa)
                </label>
                <input
                  id="qa-mpa"
                  type="number"
                  step="0.01"
                  value={mpa}
                  onChange={(e) => setMpa(e.target.value)}
                  placeholder="Measured MPa"
                  className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
                />
              </div>
            </div>

            <div>
              <label htmlFor="qa-proof" className="mb-1.5 block text-sm font-semibold">
                Lab Proof ID (optional, e.g. PRF-010)
              </label>
              <input
                id="qa-proof"
                type="text"
                value={proofRef}
                onChange={(e) => setProofRef(e.target.value)}
                placeholder="PRF-XXX"
                className="min-h-[44px] w-full max-w-sm rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
              />
            </div>

            <button type="submit" className="ml-btn-primary">
              {outcome === "Pass" ? "Certify & Release Lot" : "Record Failure & Permanently Hold"}
            </button>
          </form>
        )}
      </div>
    </AppShell>
  );
}
