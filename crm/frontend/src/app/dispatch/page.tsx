"use client";

import { useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { MessageSquare, Printer, Sparkles } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { ReleaseGateBadge } from "@/components/ReleaseGateBadge";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import type { BlockLot, Buyer, BuyerMatch, Order, Site } from "@/lib/types";

export default function DispatchPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [releasedLots, setReleasedLots] = useState<BlockLot[]>([]);
  const [buyers, setBuyers] = useState<Buyer[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [selectedLotIds, setSelectedLotIds] = useState<string[]>([]);
  const [buyerId, setBuyerId] = useState("");
  const [matches, setMatches] = useState<BuyerMatch[]>([]);
  const [latestOrder, setLatestOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadSites = () => {
      crmApi
        .listSites()
        .then((list) => {
          setSites(list);
          if (list[0]) setSiteId(list[0].id);
        })
        .catch((err) => setError(err instanceof Error ? err.message : "Connect API to load dispatch"));
    };
    loadSites();
    return subscribeDemo(loadSites);
  }, []);

  const loadDispatchData = (sid: string) => {
    Promise.all([
      crmApi.listBlocks(sid, "Released"),
      crmApi.listBuyers(sid),
      crmApi.listOrders(sid),
    ])
      .then(([lots, bList, oList]) => {
        setReleasedLots(lots);
        setBuyers(bList);
        setOrders(oList);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load dispatch data"));
  };

  useEffect(() => {
    if (!siteId) return;
    loadDispatchData(siteId);
    return subscribeDemo(() => loadDispatchData(siteId));
  }, [siteId]);

  const toggleLot = (lotId: string) => {
    setSelectedLotIds((prev) =>
      prev.includes(lotId) ? prev.filter((id) => id !== lotId) : [...prev, lotId]
    );
  };

  const runBuyerMatch = async (lotId: string) => {
    if (!siteId) return;
    try {
      const m = await crmApi.matchBuyers(siteId, lotId);
      setMatches(m);
      if (m[0]) setBuyerId(m[0].buyer.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Buyer matching failed");
    }
  };

  const handleDispatch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!siteId || !buyerId || selectedLotIds.length === 0) return;
    setError(null);
    try {
      const order = await crmApi.createOrder(siteId, {
        buyer_id: buyerId,
        block_ids: selectedLotIds,
      });
      setLatestOrder(order);
      setSelectedLotIds([]);
      loadDispatchData(siteId);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Dispatch failed");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="no-print flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1b1b22]">Released-Only Dispatch</h1>
            <p className="text-sm text-[#6b6b78]">
              Only compression-certified Released lots appear below. Held or untested lots are
              blocked at both API and PostgreSQL layers.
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
          <div className="no-print rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-4 py-3 text-sm text-[#962f21]">
            {error}
          </div>
        )}

        <form onSubmit={handleDispatch} className="no-print grid grid-cols-1 gap-6 lg:grid-cols-5">
          <section className="ml-card p-6 lg:col-span-3 space-y-4">
            <h2 className="text-base font-bold text-[#1b1b22]">
              1. Select Released Lots ({releasedLots.length} available)
            </h2>
            {releasedLots.length === 0 ? (
              <p className="text-sm text-[#6b6b78]">
                No Released lots ready for dispatch in this site.
              </p>
            ) : (
              <ul className="space-y-2.5">
                {releasedLots.map((lot) => {
                  const checked = selectedLotIds.includes(lot.id);
                  return (
                    <li
                      key={lot.id}
                      className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3.5 ${
                        checked ? "border-[#3b6fc4] bg-[#e5f4ec]/40" : "border-[#ebe8f0] bg-white"
                      }`}
                    >
                      <label className="flex min-h-[44px] cursor-pointer items-center gap-3">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleLot(lot.id)}
                          className="h-5 w-5 accent-[#3b6fc4]"
                        />
                        <div>
                          <p className="font-mono-code text-sm font-bold">{lot.lot_code}</p>
                          <p className="text-xs text-[#6b6b78]">
                            {lot.product_class} · {lot.quantity} blocks
                          </p>
                        </div>
                      </label>
                      <div className="flex items-center gap-2">
                        <ReleaseGateBadge status={lot.status} />
                        <button
                          type="button"
                          onClick={() => void runBuyerMatch(lot.id)}
                          className="ml-btn-secondary text-xs"
                        >
                          <Sparkles className="h-3.5 w-3.5" />
                          Match buyers
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>

          <section className="ml-card p-6 lg:col-span-2 space-y-4">
            <h2 className="text-base font-bold text-[#1b1b22]">2. Assign Buyer & Dispatch</h2>

            {matches.length > 0 && (
              <div className="rounded-lg border border-[#bcd6f5] bg-[#e8f1fc] p-3.5 text-xs space-y-1.5">
                <p className="font-semibold text-[#1a4f94]">Top Buyer Matches</p>
                {matches.slice(0, 3).map((m) => (
                  <p key={m.buyer.id} className="text-[#1b1b22]">
                    <strong>{m.buyer.organization_name}</strong> ({m.match_score} pts) —{" "}
                    {m.reasons.join(", ")}
                  </p>
                ))}
              </div>
            )}

            <div>
              <label htmlFor="buyer-select" className="mb-1.5 block text-sm font-semibold">
                Buyer
              </label>
              <select
                id="buyer-select"
                value={buyerId}
                onChange={(e) => setBuyerId(e.target.value)}
                className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
              >
                <option value="">Choose buyer...</option>
                {buyers.map((b) => (
                  <option key={b.id} value={b.id}>
                    {b.organization_name} ({b.delivery_district})
                  </option>
                ))}
              </select>
            </div>

            <button
              type="submit"
              disabled={!buyerId || selectedLotIds.length === 0}
              className="ml-btn-primary w-full"
            >
              Create Dispatch Slip & Notify Buyer
            </button>
          </section>
        </form>

        {/* Printable QR Dispatch Slip */}
        {latestOrder && (
          <section className="ml-card p-6 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-mono-code text-xs font-semibold uppercase text-[#3b6fc4]">
                  Dispatch Slip Ready
                </p>
                <h2 className="font-mono-code text-xl font-bold">
                  {latestOrder.dispatch_slip_code}
                </h2>
              </div>
              <div className="no-print flex flex-wrap gap-2">
                {latestOrder.whatsapp_link && (
                  <a
                    href={latestOrder.whatsapp_link}
                    target="_blank"
                    rel="noreferrer"
                    className="ml-btn-primary"
                  >
                    <MessageSquare className="h-4 w-4" />
                    Send via WhatsApp
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => window.print()}
                  className="ml-btn-secondary"
                >
                  <Printer className="h-4 w-4" />
                  Print Slip
                </button>
              </div>
            </div>
            <div className="flex flex-wrap items-center gap-6 border-t border-[#ebe8f0] pt-4">
              <QRCodeSVG
                value={`${typeof window !== "undefined" ? window.location.origin : ""}/dispatch`}
                size={96}
              />
              <dl className="grid grid-cols-2 gap-x-8 gap-y-2 text-sm">
                <div>
                  <dt className="text-xs text-[#6b6b78]">Order Code</dt>
                  <dd className="font-mono-code font-semibold">{latestOrder.order_code}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[#6b6b78]">Buyer Delivery Code</dt>
                  <dd className="font-mono-code text-lg font-bold">{latestOrder.delivery_code}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[#6b6b78]">WhatsApp Status</dt>
                  <dd className="font-semibold">{latestOrder.whatsapp_status}</dd>
                </div>
                <div>
                  <dt className="text-xs text-[#6b6b78]">Hub GSM SMS Outbox</dt>
                  <dd className="font-semibold">{latestOrder.sms_status}</dd>
                </div>
              </dl>
            </div>
          </section>
        )}

        <section className="no-print ml-card p-6">
          <h2 className="mb-3 text-base font-bold text-[#1b1b22]">Recent Dispatch Orders</h2>
          {orders.length === 0 ? (
            <p className="text-sm text-[#6b6b78]">No dispatch orders recorded yet.</p>
          ) : (
            <ul className="divide-y divide-[#ebe8f0] text-sm">
              {orders.map((o) => (
                <li key={o.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div>
                    <span className="font-mono-code font-semibold">{o.order_code}</span>
                    <span className="ml-2 text-xs text-[#6b6b78]">
                      Slip {o.dispatch_slip_code} · Code {o.delivery_code}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-xs">
                    <span>WA: {o.whatsapp_status}</span>
                    <span>SMS: {o.sms_status}</span>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </AppShell>
  );
}
