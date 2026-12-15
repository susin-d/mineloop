"use client";

import { useEffect, useState } from "react";
import { Building2, Search, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { crmApi, type ManagedUser } from "@/lib/api";
import type { Site } from "@/lib/types";

const roles = [
  ["", "No access"],
  ["OrgAdmin", "Site admin"],
  ["PlantOperator", "Plant operator"],
  ["QALabVerifier", "QA / lab verifier"],
  ["DispatchManager", "Dispatch manager"],
];
const field =
  "rounded-xl border border-[#dedbe7] bg-white px-3 py-2 text-sm min-h-11 min-w-0";

export default function Admin() {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [sites, setSites] = useState<Site[]>([]);
  const [query, setQuery] = useState("");
  const [selected, select] = useState("");
  const [busy, setBusy] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const person = users.find((u) => u.id === selected);
  const matches = users.filter((u) =>
    (u.full_name + " " + u.email)
      .toLowerCase()
      .includes(query.trim().toLowerCase()),
  );

  async function reload(action?: () => Promise<unknown>) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (action) await action();
      const people = await crmApi.users();
      const places = await crmApi.listSites();
      setUsers(people);
      setSites(places);
      select((prev) => prev || people[0]?.id || "");
      if (action) setNotice("Changes saved.");
    } catch (e) {
      setError(
        e instanceof Error ? e.message : "Could not load access settings.",
      );
    } finally {
      setBusy(false);
    }
  }
  useEffect(() => {
    void reload();
  }, []);

  return (
    <AppShell>
      <div className="space-y-5">
        <header className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="flex items-center gap-1.5 text-sm font-medium text-[#6552ae]">
              <ShieldCheck size={17} /> Super admin
            </p>
            <h1 className="mt-1 text-3xl font-semibold tracking-tight">
              Users &amp; sites
            </h1>
          </div>
          {users.length > 0 && (
            <span className="text-sm text-[#646473]">
              {users.filter((u) => u.active).length} active · {users.length}{" "}
              total · {sites.length} sites
            </span>
          )}
        </header>
        {error && (
          <p role="alert" className="rounded-xl bg-rose-50 p-4 text-rose-900">
            {error}{" "}
            <button className="underline" onClick={() => reload()}>
              Retry
            </button>
          </p>
        )}
        {notice && (
          <p
            role="status"
            className="rounded-xl bg-emerald-50 p-3 text-emerald-900"
          >
            {notice}
          </p>
        )}
        {busy && !users.length && <p role="status">Loading accounts…</p>}
        {users.length > 0 && (
          <>
            <div className="grid items-start gap-5 lg:grid-cols-[minmax(280px,2fr)_3fr]">
              <section className="ml-card min-w-0 p-4">
                <label className={field + " flex items-center gap-2"}>
                  <Search size={18} />
                  <input
                    aria-label="Search users"
                    className="min-w-0 flex-1"
                    placeholder="Search name or email"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                  />
                </label>
                <div className="mt-3 max-h-96 space-y-1 overflow-auto">
                  {!matches.length && (
                    <p className="p-3 text-sm">No matching users</p>
                  )}
                  {matches.map((u) => (
                    <button
                      key={u.id}
                      aria-pressed={selected === u.id}
                      disabled={busy}
                      onClick={() => {
                        select(u.id);
                        setNotice("");
                      }}
                      className={
                        "w-full rounded-xl p-3 text-left hover:bg-[#f4f2f7] " +
                        (selected === u.id ? "bg-[#eeebfc]" : "")
                      }
                    >
                      <span className="block truncate font-medium">
                        {u.full_name}
                      </span>
                      <span className="block truncate text-sm text-[#626272]">
                        {u.email}
                      </span>
                      <span className="text-xs">
                        {u.is_super_admin
                          ? "Super admin"
                          : !u.active
                            ? "Suspended"
                            : Object.keys(u.memberships).length +
                              " assigned sites"}
                      </span>
                    </button>
                  ))}
                </div>
              </section>
              {person && (
                <section className="ml-card min-w-0 space-y-5 p-6">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="min-w-0">
                      <h2 className="break-words text-xl font-semibold">
                        {person.full_name}
                      </h2>
                      <p className="break-all text-sm text-[#626272]">
                        {person.email}
                      </p>
                    </div>
                    {!person.is_super_admin && (
                      <button
                        className="ml-btn-secondary"
                        disabled={busy}
                        onClick={() => {
                          if (
                            window.confirm(
                              `${person.active ? "Suspend" : "Reactivate"} ${person.email} across all sites?`,
                            )
                          )
                            void reload(() =>
                              crmApi.changeAccess(person.id, {
                                active: !person.active,
                              }),
                            );
                        }}
                      >
                        {person.active ? "Suspend" : "Reactivate"}
                      </button>
                    )}
                  </div>
                  {person.is_super_admin && (
                    <p className="rounded-xl bg-[#eeebfc] p-4 text-sm">
                      You manage all sites. Your account cannot be suspended
                      here.
                    </p>
                  )}
                  <h3 className="flex items-center gap-2 font-semibold">
                    <Building2 size={18} />
                    Site access
                  </h3>
                  {!sites.length && (
                    <p className="text-sm">
                      Create your first site below to start assigning roles.
                    </p>
                  )}
                  {sites.map((s) => (
                    <label
                      className="flex flex-wrap items-center justify-between gap-3 border-t border-[#ebe8f0] pt-4"
                      key={s.id}
                    >
                      <span>
                        {s.name}
                        <small className="block text-[#646473]">
                          {s.site_code} · {s.district}, {s.state}
                        </small>
                      </span>
                      {person.is_super_admin ? (
                        <span className="text-sm">All permissions</span>
                      ) : (
                        <select
                          className={field}
                          disabled={busy}
                          value={person.memberships[s.id] || ""}
                          onChange={(e) => {
                            const role = e.target.value;
                            if (
                              window.confirm(
                                `Set ${person.email} to ${e.target.selectedOptions[0].text} at ${s.site_code}?`,
                              )
                            )
                              void reload(() =>
                                crmApi.changeAccess(
                                  person.id,
                                  { role: role || null },
                                  s.id,
                                ),
                              );
                          }}
                        >
                          {roles.map(([key, label]) => (
                            <option value={key} key={key}>
                              {label}
                            </option>
                          ))}
                        </select>
                      )}
                    </label>
                  ))}
                </section>
              )}
            </div>
            <details className="ml-card p-5" open={!sites.length}>
              <summary className="cursor-pointer font-semibold">
                Create a site
              </summary>
              <form
                className="mt-4 grid items-end gap-3 sm:grid-cols-2 lg:grid-cols-5"
                onSubmit={(e) => {
                  e.preventDefault();
                  const form = e.currentTarget;
                  const data = new FormData(form);
                  const read = (k: string) => String(data.get(k)).trim();
                  void reload(async () => {
                    await crmApi.createSite({
                      site_code: read("code").toUpperCase(),
                      name: read("name"),
                      district: read("district"),
                      state: read("state"),
                    });
                    form.reset();
                  });
                }}
              >
                {["code", "name", "district", "state"].map((k) => (
                  <label key={k} className="grid gap-1 text-sm capitalize">
                    {k}
                    <input
                      className={field}
                      name={k}
                      required
                      minLength={2}
                      maxLength={k === "code" ? 12 : 80}
                      pattern={k === "code" ? "[A-Za-z0-9]{2,12}" : undefined}
                    />
                  </label>
                ))}
                <button className="ml-btn-primary" disabled={busy}>
                  Create site
                </button>
              </form>
            </details>
          </>
        )}
      </div>
    </AppShell>
  );
}
