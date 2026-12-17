"use client";

import { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { PhotoProofUpload } from "@/components/PhotoProofUpload";
import { VoiceInputField } from "@/components/VoiceInputField";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import type { Batch, Site } from "@/lib/types";

export default function BatchesPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState<string>("");
  const [batches, setBatches] = useState<Batch[]>([]);
  const [statusVal, setStatusVal] = useState("Intake");
  const [notes, setNotes] = useState("");
  const [photoKey, setPhotoKey] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const loadSites = () => {
      crmApi
        .listSites()
        .then((list) => {
          setSites(list);
          if (list[0]) setSiteId(list[0].id);
        })
        .catch((err) => setError(err instanceof Error ? err.message : "Connect API to load sites"));
    };
    loadSites();
    return subscribeDemo(loadSites);
  }, []);

  useEffect(() => {
    if (!siteId) return;
    const load = () => {
      crmApi
        .listBatches(siteId)
        .then(setBatches)
        .catch((err) => setError(err instanceof Error ? err.message : "Failed to load batches"));
    };
    load();
    return subscribeDemo(load);
  }, [siteId]);

  const handleCreateBatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!siteId) return;
    setSaving(true);
    setError(null);
    try {
      const created = await crmApi.createBatch(siteId, {
        dewatering_status: statusVal,
        evidence_photo_key: photoKey,
        notes: notes || null,
      });
      setBatches((prev) => [created, ...prev]);
      setNotes("");
      setPhotoKey(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not log batch");
    } finally {
      setSaving(false);
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1b1b22]">Dewatering Batches</h1>
            <p className="text-sm text-[#6b6b78]">
              Voice-first and photo-backed pit-sludge batch intake linked to site hub water
              telemetry.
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

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-5">
          <form onSubmit={handleCreateBatch} className="ml-card space-y-4 p-6 lg:col-span-2">
            <h2 className="text-base font-bold text-[#1b1b22]">Start New Batch</h2>
            <div>
              <label
                htmlFor="dewatering-status"
                className="mb-1.5 block text-sm font-semibold text-[#1b1b22]"
              >
                Dewatering Status
              </label>
              <select
                id="dewatering-status"
                value={statusVal}
                onChange={(e) => setStatusVal(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
              >
                <option value="Intake">Intake</option>
                <option value="Dewatering">Dewatering</option>
                <option value="CakeReady">Cake Ready</option>
              </select>
            </div>

            <VoiceInputField
              id="batch-notes"
              label="Operator Flocculation & Dewatering Notes"
              value={notes}
              onChange={setNotes}
            />

            {siteId && (
              <PhotoProofUpload
                siteId={siteId}
                category="batch_photo"
                label="Instrument / Dewatering Bag Photo Proof"
                onUploaded={setPhotoKey}
              />
            )}

            <button type="submit" disabled={saving || !siteId} className="ml-btn-primary w-full">
              {saving ? "Saving batch..." : "Record batch intake"}
            </button>
          </form>

          <section className="ml-card p-6 lg:col-span-3">
            <h2 className="mb-4 text-base font-bold text-[#1b1b22]">Recent Quarry Batches</h2>
            {batches.length === 0 ? (
              <p className="text-sm text-[#6b6b78]">No batches recorded for this site yet.</p>
            ) : (
              <ul className="divide-y divide-[#ebe8f0]">
                {batches.map((b) => (
                  <li key={b.id} className="flex flex-wrap items-center justify-between gap-2 py-3.5">
                    <div>
                      <p className="font-mono-code text-sm font-bold text-[#1b1b22]">
                        {b.batch_code}
                      </p>
                      <p className="text-xs text-[#6b6b78]">
                        {new Date(b.intake_at).toLocaleString()}
                        {b.notes ? ` · ${b.notes}` : ""}
                      </p>
                    </div>
                    <span className="rounded-md border border-[#ebe8f0] bg-[#f3f1f7] px-2.5 py-1 text-xs font-semibold">
                      {b.dewatering_status}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
