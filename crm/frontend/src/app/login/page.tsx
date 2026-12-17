"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Eye, EyeOff, Lock } from "lucide-react";
import { Suspense, useState } from "react";
import { MineLoopMark } from "@/components/AppShell";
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
      const home = user.is_super_admin ? "/admin" : window.matchMedia("(max-width: 767px)").matches ? "/operator" : "/dashboard";
      router.push(params.has("next") && /^\/[a-z]/i.test(nextPath) ? nextPath : home);
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="w-full max-w-sm">
      <div className="mb-6 space-y-1.5">
        <h1 className="text-3xl font-bold text-[#1b1b22]">Sign in</h1>
        <p className="text-sm text-[#6b6b78]">
          Use your work email to access MineLoop CRM.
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
    </div>
  );
}

export default function LoginPage() {
  return (
    <main id="main-content" className="grid min-h-dvh place-items-center p-4 sm:p-8">
      <div className="grid w-full max-w-5xl overflow-hidden rounded-[28px] bg-white shadow-xl shadow-indigo-950/10 md:grid-cols-2">
        <section className="relative isolate flex flex-col justify-between overflow-hidden bg-linear-to-br from-[#19182e] via-[#333465] to-[#236579] p-6 text-white md:min-h-[560px] md:p-10 lg:p-14">
          <Link href="/" className="flex w-fit items-center gap-2 text-xl font-medium">
            <MineLoopMark /> MineLoop
          </Link>
          <div className="my-auto hidden pb-16 md:block">
            <h2 className="text-4xl leading-tight font-medium lg:text-5xl">From pit to<br />passport.</h2>
            <p className="mt-5 max-w-xs text-sm leading-6 text-indigo-100">
              Track recovered water, check strength tests, and follow each block lot through dispatch.
            </p>
          </div>
          <svg aria-hidden="true" className="absolute inset-x-0 bottom-0 -z-10 w-full" viewBox="0 0 500 200" fill="none">
            {Array.from({ length: 32 }, (_, i) => (
              <path key={i} d={`M-10 ${48+i*6} C160 ${-35+i*8} 230 ${270+i*2} 510 ${10+i*5}`} stroke="#99edee" strokeOpacity=".42" />
            ))}
          </svg>
        </section>
        <div className="grid place-items-center px-6 py-10 sm:p-12">
          <Suspense fallback={<p>Loading...</p>}>
            <LoginForm />
          </Suspense>
        </div>
      </div>
    </main>
  );
}
