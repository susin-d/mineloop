"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Bell,
  Boxes,
  Droplets,
  LayoutGrid,
  LogOut,
  Radio,
  Settings,
  Truck,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { mountAssistant } from "@/lib/assistant";
import { crmApi } from "@/lib/api";
import { subscribeDemo } from "@/lib/demoStore";
import { HiddenDemoPanel } from "@/components/HiddenDemoPanel";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", shortLabel: "Home", icon: LayoutGrid },
  { href: "/batches", label: "Batches", shortLabel: "Batches", icon: Droplets },
  { href: "/blocks", label: "Blocks & QA", shortLabel: "Blocks", icon: Boxes },
  { href: "/dispatch", label: "Dispatch", shortLabel: "Dispatch", icon: Truck },
  { href: "/hubs", label: "Site hubs", shortLabel: "Hubs", icon: Radio },
];

// The laptop dashboard's eight views, mirrored read-only in the CRM (D-85, D-86).
// Paths match the hub's own pages (http://127.0.0.1:5000/<path>).
export const HUB_VIEWS = [
  { href: "/hubs", label: "Overview" },
  { href: "/hubs/mega", label: "Station 1" },
  { href: "/hubs/uno", label: "Station 2" },
  { href: "/hubs/pit", label: "Station 3" },
  { href: "/hubs/signals", label: "Signals" },
  { href: "/hubs/firmware", label: "Firmware" },
  { href: "/hubs/health", label: "Health" },
  { href: "/hubs/activity", label: "Activity" },
];

/** MineLoop mark: a water drop resting on a block (closed loop of water and cake). */
export function MineLoopMark({ className = "h-9 w-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} aria-hidden="true">
      <defs>
        <linearGradient id="ml-mark" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#b48ae8" />
          <stop offset="0.55" stopColor="#6f9fe6" />
          <stop offset="1" stopColor="#4fc3b0" />
        </linearGradient>
      </defs>
      <rect x="5" y="22" width="30" height="13" rx="4" fill="none" stroke="url(#ml-mark)" strokeWidth="3" />
      <path
        d="M20 4c4.8 5.6 7.2 9.4 7.2 12.3A7.2 7.2 0 0 1 12.8 16.3C12.8 13.4 15.2 9.6 20 4Z"
        fill="url(#ml-mark)"
      />
      <path d="M12 28.5h16" stroke="url(#ml-mark)" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

function initials(name: string | null): string {
  if (!name) return "ML";
  const parts = name.trim().split(/\s+/);
  return ((parts[0]?.[0] ?? "") + (parts[1]?.[0] ?? "")).toUpperCase() || "ML";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [userName, setUserName] = useState<string | null>(null);
  const [superAdmin, setSuperAdmin] = useState(false);
  const [isAdmin, setIsAdmin] = useState(false);
  const [openFaults, setOpenFaults] = useState(0);
  const [menuOpen, setMenuOpen] = useState(false);
  const [demoOpen, setDemoOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  const logoClicks = useRef<number[]>([]);

  const updateDemoOpen = (updater: boolean | ((prev: boolean) => boolean)) => {
    setDemoOpen((prev) => {
      const next = typeof updater === "function" ? updater(prev) : updater;
      try {
        window.sessionStorage.setItem("mineloop_crm_demo_panel_open", next ? "1" : "0");
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  useEffect(() => {
    try {
      if (window.sessionStorage.getItem("mineloop_crm_demo_panel_open") === "1") {
        setDemoOpen(true);
      }
    } catch {
      // ignore storage errors
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.altKey && e.shiftKey && e.key.toLowerCase() === "d") {
        e.preventDefault();
        updateDemoOpen((v) => !v);
      } else if (e.key === "Escape") {
        updateDemoOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const handleBrandClick = (e: React.MouseEvent) => {
    const now = Date.now();
    logoClicks.current = logoClicks.current.filter((t) => now - t < 2500);
    logoClicks.current.push(now);
    if (logoClicks.current.length >= 2) {
      e.preventDefault();
    }
    if (logoClicks.current.length >= 5) {
      logoClicks.current = [];
      updateDemoOpen((v) => !v);
    }
  };

  useEffect(() => {
    crmApi
      .me()
      .then((res) => {
        setUserName(res.user.full_name);
        setIsAdmin(res.user.is_org_admin);
        setSuperAdmin(res.user.is_super_admin);
      })
      .catch(() => setUserName(null));

    const loadFaults = () => {
      // Bell badge: faults reported by site hubs and not yet cleared (read-only, D-27).
      crmApi
        .listSites()
        .then(async (sites) => {
          let total = 0;
          for (const s of sites.slice(0, 5)) {
            try {
              const hubs = await crmApi.listHubHealth(s.id);
              total += hubs.reduce((n, h) => n + h.open_faults.length, 0);
            } catch {
              // roles without hub access simply see no badge
            }
          }
          setOpenFaults(total);
        })
        .catch(() => setOpenFaults(0));
    };
    loadFaults();
    return subscribeDemo(loadFaults);
  }, []);

  useEffect(() => {
    if (!menuOpen) return;
    const close = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [menuOpen]);

  const handleSignOut = async () => {
    try {
      await crmApi.logout();
    } catch {
      // ignore network error on sign out
    }
    document.cookie = "mineloop_auth_hint=; Path=/; Max-Age=0; SameSite=Lax";
    router.push("/login");
    router.refresh();
  };

  useEffect(() => {
    if (userName) return mountAssistant(crmApi.ask, "CRM " + (NAV_ITEMS.find(
      item => pathname === item.href || pathname.startsWith(item.href + "/")
    )?.label ?? "workspace"), { stt: crmApi.stt, tts: crmApi.tts });
  }, [userName, pathname]);

  const isActive = (href: string) => pathname === href || pathname.startsWith(`${href}/`);

  return (
    <div className="ml-workspace min-h-screen max-md:pb-24">
      <div className="px-3 md:px-0">
        <div className="md:ml-frame md:flex md:gap-5 md:pr-5 print:block">
          <header className="no-print sticky top-0 z-30 -mx-3 flex h-[var(--ml-nav-h)] items-center justify-between gap-3 bg-[#f4f2f7]/80 px-3 backdrop-blur md:mx-0 md:h-dvh md:min-h-[400px] md:w-20 md:shrink-0 md:flex-col md:justify-start md:border-r md:border-[#ebe8f0] md:bg-transparent md:py-4 md:backdrop-blur-none lg:w-48 lg:px-3.5">
            <Link href="/dashboard" aria-label="MineLoop" onClick={handleBrandClick} className="flex min-h-[40px] shrink-0 items-center gap-2.5 px-1">
              <MineLoopMark className="h-8 w-8" />
              <span className="md:max-lg:hidden text-lg font-semibold tracking-tight">MineLoop</span>
            </Link>

            <nav aria-label="Workspace navigation" className="ml-scroll-thin hidden w-full flex-1 flex-col gap-1 overflow-y-auto pb-2 pt-3 md:flex">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = isActive(item.href);
                if (item.href === "/hubs")
                  return (
                    <div key={item.href} role="group" aria-label={item.label} className="mt-2.5 grid gap-0.5">
                      <span className="flex items-center gap-2 px-3 pb-1 text-[11px] font-semibold uppercase tracking-wider text-[#6b6b78] max-lg:justify-center">
                        <Icon className="h-3.5 w-3.5 shrink-0" strokeWidth={1.75} />
                        <span className="hidden lg:inline">{item.label}</span>
                      </span>
                      {HUB_VIEWS.map((view, i) => (
                        <Link
                          key={view.href}
                          href={view.href}
                          aria-current={pathname === view.href ? "page" : undefined}
                          aria-label={`Site hubs · ${view.label}`}
                          title={view.label}
                          className="ml-nav-item ml-nav-subitem group"
                        >
                          <i
                            aria-hidden="true"
                            className="font-mono-code text-[11px] font-semibold not-italic opacity-70 group-aria-[current=page]:text-[#c8bcff] group-aria-[current=page]:opacity-100"
                          >
                            {String(i + 1).padStart(2, "0")}
                          </i>
                          <span className="hidden lg:inline">{view.label}</span>
                        </Link>
                      ))}
                    </div>
                  );
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    aria-current={active ? "page" : undefined}
                    aria-label={item.label}
                    title={item.label}
                    className="ml-nav-item"
                  >
                    <Icon className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} />
                    <span className="hidden lg:inline">{item.label}</span>
                  </Link>
                );
              })}
            </nav>

            <div className="flex shrink-0 items-center gap-2 md:w-full md:justify-center md:border-t md:border-[#ebe8f0]/80 md:pt-3 md:max-lg:flex-col">
              <Link
                href="/hubs"
                className="ml-icon-btn relative"
                aria-label={
                  openFaults ? `${openFaults} open hub fault(s): open Site hubs` : "Site hubs: no open faults"
                }
                title={openFaults ? `${openFaults} open hub fault(s)` : "No open hub faults"}
              >
                <Bell className="h-[18px] w-[18px]" strokeWidth={1.75} />
                {openFaults > 0 && (
                  <span className="absolute -right-0.5 -top-0.5 flex h-[18px] min-w-[18px] items-center justify-center rounded-full bg-[#c23a2b] px-1 text-[10px] font-semibold text-white ring-2 ring-white">
                    {openFaults > 99 ? "99+" : openFaults}
                  </span>
                )}
              </Link>
              <Link
                href="/settings"
                aria-current={isActive("/settings") ? "page" : undefined}
                className="ml-icon-btn max-sm:!hidden md:max-lg:!hidden"
                aria-label="Settings"
                title="Settings"
              >
                <Settings className="h-[18px] w-[18px]" strokeWidth={1.75} />
              </Link>
              <div className="relative" ref={menuRef}>
                <button
                  type="button"
                  onClick={() => setMenuOpen((v) => !v)}
                  aria-haspopup="menu"
                  aria-expanded={menuOpen}
                  aria-label="Account menu"
                  className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-[#d9c5f7] via-[#c4daf7] to-[#bfeee3] text-sm font-semibold text-[#1b1b22] ring-2 ring-white"
                >
                  {initials(userName)}
                </button>
                {menuOpen && (
                  <div
                    role="menu"
                    className="absolute right-0 top-[52px] md:bottom-[52px] md:left-0 md:right-auto md:top-auto lg:-left-28 z-40 w-60 rounded-2xl border border-[#ebe8f0] bg-white p-2 shadow-xl"
                  >
                    <div className="px-3 py-2">
                      <p className="truncate text-sm font-medium">{userName ?? "Signed out"}</p>
                      {superAdmin ? (
                        <Link href="/admin" role="menuitem" className="block py-2 text-sm font-semibold text-[#3b6fc4]">
                          Super admin · Users &amp; sites
                        </Link>
                      ) : isAdmin && <p className="text-xs text-[#6b6b78]">Site admin</p>}
                    </div>
                    <Link
                      href="/settings"
                      role="menuitem"
                      className="flex min-h-[40px] items-center gap-2 rounded-xl px-3 text-sm hover:bg-[#f3f1f7]"
                    >
                      <Settings className="h-4 w-4" /> Settings
                    </Link>
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => void handleSignOut()}
                      className="flex min-h-[40px] w-full items-center gap-2 rounded-xl px-3 text-sm hover:bg-[#f3f1f7]"
                    >
                      <LogOut className="h-4 w-4" /> Sign out
                    </button>
                  </div>
                )}
              </div>
            </div>
          </header>

          <main id="main-content" className="min-w-0 flex-1 pt-3 md:py-5 md:pb-20">
            {children}
          </main>
        </div>
      </div>

      {/* Mobile bottom navigation (< 768px): one-handed on a site phone or tablet */}
      <nav
        aria-label="Mobile workspace navigation"
        className="no-print fixed inset-x-3 bottom-3 z-40 rounded-[26px] border border-white bg-white/90 shadow-lg backdrop-blur safe-pb md:hidden"
      >
        <div className="grid grid-cols-5 gap-1 px-1.5 pt-1.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = isActive(item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={`flex min-h-[50px] flex-col items-center justify-center gap-0.5 rounded-2xl px-1 text-[11px] font-medium transition-colors ${
                  active ? "bg-[#1b1b22] text-white" : "text-[#494955] hover:bg-[#f3f1f7]"
                }`}
              >
                <Icon className="h-[18px] w-[18px]" strokeWidth={1.75} />
                <span className="truncate">{item.shortLabel}</span>
              </Link>
            );
          })}
        </div>
      </nav>
      <HiddenDemoPanel open={demoOpen} onClose={() => updateDemoOpen(false)} />
    </div>
  );
}
