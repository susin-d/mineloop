"use client";

import { useEffect, useState } from "react";
import { KeyRound, Radio } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { crmApi } from "@/lib/api";
import type { EdgeDevice, NotificationConfig, Site } from "@/lib/types";

export default function SettingsPage() {
  const [sites, setSites] = useState<Site[]>([]);
  const [siteId, setSiteId] = useState("");
  const [devices, setDevices] = useState<EdgeDevice[]>([]);
  const [newDeviceName, setNewDeviceName] = useState("");
  const [provisionedKey, setProvisionedKey] = useState<string | null>(null);
  const [notif, setNotif] = useState<NotificationConfig | null>(null);
  const [phonesText, setPhonesText] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    crmApi
      .listSites()
      .then((list) => {
        setSites(list);
        if (list[0]) setSiteId(list[0].id);
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Connect API to load settings"));
  }, []);

  useEffect(() => {
    if (!siteId) return;
    Promise.all([crmApi.listEdgeDevices(siteId), crmApi.getNotificationConfig(siteId)])
      .then(([dList, cfg]) => {
        setDevices(dList);
        setNotif(cfg);
        setPhonesText(cfg.operator_alert_phones.join(", "));
      })
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load site config"));
  }, [siteId]);

  const handleProvisionDevice = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!siteId || !newDeviceName.trim()) return;
    setError(null);
    try {
      const res = await crmApi.provisionEdgeDevice(siteId, newDeviceName.trim());
      setProvisionedKey(res.raw_api_key);
      setNewDeviceName("");
      setDevices(await crmApi.listEdgeDevices(siteId));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not provision Pi device");
    }
  };

  const handleSaveNotifications = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!siteId || !notif) return;
    setError(null);
    setSavedMsg(null);
    try {
      const phones = phonesText
        .split(",")
        .map((p) => p.trim())
        .filter(Boolean);
      const updated = await crmApi.updateNotificationConfig(siteId, {
        operator_alert_phones: phones,
        sms_enabled: notif.sms_enabled,
        whatsapp_mode: notif.whatsapp_mode,
        sms_min_interval_s: notif.sms_min_interval_s,
      });
      setNotif(updated);
      setSavedMsg("Notification routing saved.");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to save notification config");
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#1b1b22]">Site, Edge & SMS Settings</h1>
            <p className="text-sm text-[#6b6b78]">
              Provision Raspberry Pi hub API keys and manage centralized SMS & WhatsApp routing.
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
        {savedMsg && (
          <div className="rounded-lg border border-[#a8d8bf] bg-[#e5f4ec] px-4 py-3 text-sm text-[#175438]">
            {savedMsg}
          </div>
        )}

        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          {/* Raspberry Pi Edge Devices */}
          <section className="ml-card p-6 space-y-4">
            <div className="flex items-center gap-2">
              <Radio className="h-5 w-5 text-[#3b6fc4]" />
              <h2 className="text-base font-bold text-[#1b1b22]">Raspberry Pi Edge Hubs</h2>
            </div>

            <form onSubmit={handleProvisionDevice} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={newDeviceName}
                onChange={(e) => setNewDeviceName(e.target.value)}
                placeholder="e.g. pi3-bench"
                pattern="[A-Za-z0-9][A-Za-z0-9_\-]{1,79}"
                title="Letters, digits, - and _. This becomes MINELOOP_HUB_ID in the hub's hub.env."
                className="min-h-[44px] flex-1 rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
              />
              <button type="submit" disabled={!siteId} className="ml-btn-primary">
                <KeyRound className="h-4 w-4" />
                Mint Key
              </button>
            </form>

            {provisionedKey && (
              <div className="rounded-lg border border-[#e7cfa0] bg-[#fbf3e4] p-3.5 text-xs space-y-1">
                <p className="font-semibold text-[#8a510c]">
                  Copy this hub key now (shown once only):
                </p>
                <p className="font-mono-code break-all font-bold text-[#1b1b22]">{provisionedKey}</p>
                <p className="text-[#6b6b78]">
                  On the Pi, put it in <span className="font-mono-code">crm/iot/config/hub.env</span>{" "}
                  as <span className="font-mono-code">MINELOOP_EDGE_DEVICE_KEY</span>, with the
                  hub name above as <span className="font-mono-code">MINELOOP_HUB_ID</span>, then run{" "}
                  <span className="font-mono-code">python3 -m hub_agent doctor</span>.
                </p>
              </div>
            )}

            <ul className="divide-y divide-[#ebe8f0] text-sm">
              {devices.map((d) => (
                <li key={d.id} className="flex items-center justify-between py-2.5">
                  <span className="font-semibold">{d.device_name}</span>
                  <span className="font-mono-code text-xs text-[#6b6b78]">
                    {d.last_seen_at
                      ? `Last contact ${new Date(d.last_seen_at).toLocaleString()}`
                      : "Never connected"}
                    {d.agent_version ? ` · agent ${d.agent_version}` : ""}
                  </span>
                </li>
              ))}
            </ul>
          </section>

          {/* Centralized SMS & WhatsApp Routing */}
          <section className="ml-card p-6 space-y-4">
            <h2 className="text-base font-bold text-[#1b1b22]">Centralized SMS & WhatsApp Config</h2>
            {notif ? (
              <form onSubmit={handleSaveNotifications} className="space-y-4">
                <div>
                  <label htmlFor="alert-phones" className="mb-1.5 block text-sm font-semibold">
                    Operator alert numbers for CRM messages (comma-separated, E.164). Fault alerts
                    are sent on site by the hub&apos;s own modem.
                  </label>
                  <input
                    id="alert-phones"
                    type="text"
                    value={phonesText}
                    onChange={(e) => setPhonesText(e.target.value)}
                    placeholder="+91XXXXXXXXXX"
                    className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
                  />
                </div>

                <div>
                  <label htmlFor="wa-mode" className="mb-1.5 block text-sm font-semibold">
                    WhatsApp Delivery Mode
                  </label>
                  <select
                    id="wa-mode"
                    value={notif.whatsapp_mode}
                    onChange={(e) =>
                      setNotif({
                        ...notif,
                        whatsapp_mode: e.target.value as NotificationConfig["whatsapp_mode"],
                      })
                    }
                    className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3 text-sm"
                  >
                    <option value="wa_me">Click-to-Chat (wa.me fallback)</option>
                    <option value="cloud_api">Meta WhatsApp Cloud API</option>
                    <option value="disabled">Disabled</option>
                  </select>
                </div>

                <label className="flex min-h-[44px] cursor-pointer items-center gap-3 text-sm font-semibold">
                  <input
                    type="checkbox"
                    checked={notif.sms_enabled}
                    onChange={(e) => setNotif({ ...notif, sms_enabled: e.target.checked })}
                    className="h-5 w-5 accent-[#3b6fc4]"
                  />
                  Enable Raspberry Pi GSM SMS Outbox
                </label>

                <button type="submit" className="ml-btn-primary">
                  Save notification config
                </button>
              </form>
            ) : (
              <p className="text-sm text-[#6b6b78]">Select a site to configure notifications.</p>
            )}
          </section>
        </div>
      </div>
    </AppShell>
  );
}
