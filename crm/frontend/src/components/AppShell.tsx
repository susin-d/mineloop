"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Boxes,
  Droplets,
  LayoutGrid,
  LogOut,
  Radio,
  Settings,
  Truck,
  UserCircle2,
} from "lucide-react";
import { useEffect, useState } from "react";
import { crmApi } from "@/lib/api";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard", shortLabel: "Home", icon: LayoutGrid },
  { href: "/batches", label: "Batches", shortLabel: "Batches", icon: Droplets },
  { href: "/blocks", label: "Blocks & QA", shortLabel: "Blocks", icon: Boxes },
  { href: "/dispatch", label: "Dispatch", shortLabel: "Dispatch", icon: Truck },
  { href: "/hubs", label: "Site hubs", shortLabel: "Hubs", icon: Radio },
  { href: "/settings", label: "Settings", shortLabel: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [userName, setUserName] = useState<string | null>(null);
  const [isAdmin, setIsAdmin] = useState(false);

  useEffect(() => {
    crmApi
      .me()
      .then((res) => {
        setUserName(res.user.full_name);
        setIsAdmin(res.user.is_org_admin);
      })
      .catch(() => {
        setUserName(null);
      });
  }, []);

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

  return (
    <div className="min-h-screen bg-[#f6f5f1] text-[#181a18] pb-20 md:pb-0">
      {/* Top Bar — clean across 320px to ultrawide */}
      <header className="no-print sticky top-0 z-30 border-b border-[#dad6cc] bg-[#f6f5f1]/95 backdrop-blur">
        <div className="ml-wrap flex h-16 items-center justify-between gap-3">
          <div className="flex items-center gap-4 min-w-0">
            <Link href="/dashboard" className="flex min-h-[44px] items-center gap-2.5 shrink-0">
              <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#1f5c4d] font-mono-code text-sm font-bold text-white">
                ML
              </span>
              <span className="text-base font-bold tracking-tight">MineLoop CRM</span>
            </Link>

            <nav aria-label="Workspace navigation" className="hidden items-center gap-1 md:flex">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                const active = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg px-3 text-sm font-semibold transition-colors ${
                      active
                        ? "bg-[#181a18] text-white"
                        : "text-[#3f443e] hover:bg-[#eeece5] hover:text-[#181a18]"
                    }`}
                  >
                    <Icon className="h-4 w-4 shrink-0" />
                    <span className="hidden lg:inline">{item.label}</span>
                    <span className="lg:hidden">{item.shortLabel}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {userName && (
              <div className="hidden items-center gap-2 rounded-lg border border-[#dad6cc] bg-white px-3 py-1.5 text-xs sm:flex">
                <UserCircle2 className="h-4 w-4 text-[#1f5c4d]" />
                <span className="max-w-[140px] truncate font-semibold text-[#181a18]">
                  {userName}
                </span>
                {isAdmin && (
                  <span className="rounded bg-[#e5f4ec] px-1.5 py-0.5 text-[10px] font-bold text-[#175438]">
                    Admin
                  </span>
                )}
              </div>
            )}
            <button
              type="button"
              onClick={() => void handleSignOut()}
              className="ml-btn-secondary text-xs sm:text-sm"
              aria-label="Sign out of MineLoop CRM"
            >
              <LogOut className="h-4 w-4" />
              <span className="hidden sm:inline">Sign out</span>
            </button>
          </div>
        </div>
      </header>

      <main id="main-content" className="ml-wrap py-6 sm:py-8">
        {children}
      </main>

      {/* Mobile Bottom Navigation Bar (< 768px) — one-handed quarry tablet/phone friendly */}
      <nav
        aria-label="Mobile workspace navigation"
        className="no-print fixed inset-x-0 bottom-0 z-40 border-t border-[#dad6cc] bg-white/95 backdrop-blur safe-pb md:hidden"
      >
        <div className="grid grid-cols-5 gap-1 px-1 pt-1">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex min-h-[48px] flex-col items-center justify-center gap-0.5 rounded-lg px-1 text-[11px] font-semibold transition-colors ${
                  active ? "bg-[#181a18] text-white" : "text-[#494e48] hover:bg-[#eeece5]"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="truncate">{item.shortLabel}</span>
              </Link>
            );
          })}
        </div>
      </nav>
    </div>
  );
}
