"use client";

import Link from "next/link";
import { Menu, X } from "lucide-react";
import { useEffect, useState } from "react";

const PUBLIC_LINKS = [
  { href: "/#release-gate", label: "Release Gate" },
  { href: "/#passport", label: "QR Passport" },
  { href: "/#edge", label: "Quarry Edge" },
];

export function PublicNav() {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  return (
    <header className="sticky top-0 z-40 border-b border-[#ebe8f0] bg-[#f4f2f7]/95 backdrop-blur">
      <div className="ml-wrap flex h-16 items-center justify-between gap-4">
        <Link href="/" className="flex min-h-[44px] items-center gap-2.5 shrink-0">
          <span className="flex h-8 w-8 items-center justify-center rounded-md bg-[#3b6fc4] font-mono-code text-sm font-bold text-white">
            ML
          </span>
          <span className="text-base font-bold tracking-tight text-[#1b1b22]">MineLoop</span>
        </Link>

        <nav aria-label="Product sections" className="hidden items-center gap-1 md:flex">
          {PUBLIC_LINKS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="inline-flex min-h-[44px] items-center rounded-lg px-3.5 text-sm font-semibold text-[#3b3b46] transition-colors hover:bg-[#f3f1f7] hover:text-[#1b1b22]"
            >
              {item.label}
            </Link>
          ))}
        </nav>

        <div className="hidden items-center gap-2.5 md:flex">
          <Link href="/login" className="ml-btn-secondary">
            Sign in
          </Link>
          <Link href="/signup" className="ml-btn-primary">
            Start quarry workspace
          </Link>
        </div>

        <button
          type="button"
          onClick={() => setOpen((v) => !v)}
          aria-expanded={open}
          aria-label={open ? "Close navigation menu" : "Open navigation menu"}
          className="inline-flex min-h-[44px] min-w-[44px] items-center justify-center rounded-lg border border-[#ebe8f0] bg-white text-[#1b1b22] md:hidden"
        >
          {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <div className="border-t border-[#ebe8f0] bg-[#f4f2f7] px-4 py-4 md:hidden">
          <nav aria-label="Mobile menu" className="flex flex-col gap-2">
            {PUBLIC_LINKS.map((item) => (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setOpen(false)}
                className="inline-flex min-h-[44px] items-center rounded-lg px-3 text-base font-semibold text-[#1b1b22] hover:bg-[#f3f1f7]"
              >
                {item.label}
              </Link>
            ))}
            <div className="mt-2 grid grid-cols-1 gap-2 border-t border-[#ebe8f0] pt-3">
              <Link href="/login" onClick={() => setOpen(false)} className="ml-btn-secondary w-full">
                Sign in
              </Link>
              <Link href="/signup" onClick={() => setOpen(false)} className="ml-btn-primary w-full">
                Start quarry workspace
              </Link>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
