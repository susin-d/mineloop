"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Eye, EyeOff, Lock, ShieldCheck } from "lucide-react";
import { Suspense, useState } from "react";
import { PublicNav } from "@/components/PublicNav";
import { crmApi } from "@/lib/api";

function LoginForm() {
  const router = useRouter();
  const params = useSearchParams();
  const nextPath = params.get("next") || "/dashboard";

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!email.trim() || !password) {
      setError("Enter both your work email and password.");
      return;
    }
    setSubmitting(true);
    try {
      const { user } = await crmApi.login({ email: email.trim(), password });
      document.cookie = "mineloop_auth_hint=1; Path=/; Max-Age=86400; SameSite=Lax";
      const home = user.is_super_admin ? "/admin" : "/dashboard";
      router.push(params.has("next") && /^\/[a-z]/i.test(nextPath) ? nextPath : home);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="ml-wrap py-10 sm:py-16">
      <div className="mx-auto grid max-w-4xl grid-cols-1 gap-8 lg:grid-cols-12 lg:items-center">
        <div className="ml-card p-6 sm:p-8 lg:col-span-7">
          <div className="mb-6 space-y-1.5">
            <h1 className="text-2xl font-bold text-[#1b1b22]">Sign in to MineLoop CRM</h1>
            <p className="text-sm text-[#6b6b78]">
              Access your quarry site batches, QA release gate, and dispatch orders.
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="mb-4 rounded-lg border border-[#e6b6ae] bg-[#fbeae7] px-4 py-3 text-sm text-[#962f21]"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4" noValidate>
            <div>
              <label htmlFor="login-email" className="mb-1.5 block text-sm font-semibold">
                Work email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="operator@quarry.example"
                className="min-h-[44px] w-full rounded-xl border border-[#ebe8f0] bg-white px-3.5 text-sm"
              />
            </div>

            <div>
              <label htmlFor="login-password" className="mb-1.5 block text-sm font-semibold">
                Password
              </label>
              <div className="relative">
                <input
                  id="login-password"
                  type={showPw ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="min-h-[44px] w-full rounded-lg border border-[#ebe8f0] bg-white pl-3.5 pr-12 text-sm"
                />
                <button
                  type="button"
                  onClick={() => setShowPw((v) => !v)}
                  aria-label={showPw ? "Hide password" : "Show password"}
                  className="absolute right-1 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-md text-[#6b6b78] hover:text-[#1b1b22]"
                >
                  {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={submitting} className="ml-btn-primary w-full">
              <Lock className="h-4 w-4" />
              {submitting ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-5 text-center text-sm text-[#6b6b78]">
            New quarry site?{" "}
            <Link href="/signup" className="font-semibold text-[#3b6fc4] hover:underline">
              Create workspace account
            </Link>
          </p>
        </div>

        <aside className="space-y-4 lg:col-span-5">
          <div className="ml-card p-5 space-y-3">
            <div className="flex items-center gap-2 text-[#1f6b48]">
              <ShieldCheck className="h-5 w-5" />
              <h2 className="text-sm font-bold text-[#1b1b22]">Session & Role Protection</h2>
            </div>
            <ul className="space-y-2 text-xs leading-relaxed text-[#6b6b78]">
              <li>Signed HttpOnly session cookies (SameSite=Lax) protect every API call.</li>
              <li>Site-scoped RBAC separates Plant Operator, QA Verifier, and Dispatch actions.</li>
              <li>Buyers never need an account to scan public QR Block Passports.</li>
            </ul>
          </div>
        </aside>
      </div>
    </div>
  );
}

export default function LoginPage() {
  return (
    <div className="min-h-screen bg-[#f4f2f7] text-[#1b1b22]">
      <PublicNav />
      <main id="main-content">
        <Suspense fallback={<div className="ml-wrap py-16 text-sm text-[#6b6b78]">Loading...</div>}>
          <LoginForm />
        </Suspense>
      </main>
    </div>
  );
}
