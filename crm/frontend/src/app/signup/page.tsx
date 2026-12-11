"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { Check, Eye, EyeOff, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { PublicNav } from "@/components/PublicNav";
import { crmApi } from "@/lib/api";

export default function SignupPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [role, setRole] = useState("OrgAdmin");
  const [siteCode, setSiteCode] = useState("");
  const [siteName, setSiteName] = useState("");
  const [district, setDistrict] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const hasMinLen = password.length >= 10;
  const hasMixed = /[A-Za-z]/.test(password) && /\d/.test(password);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    if (!fullName.trim() || !email.trim()) {
      setError("Enter your full name and work email.");
      return;
    }
    if (!hasMinLen) {
      setError("Password must be at least 10 characters.");
      return;
    }
    setSubmitting(true);
    try {
      await crmApi.signup({
        full_name: fullName.trim(),
        email: email.trim(),
        password,
        role,
        site_code: siteCode.trim().toUpperCase() || undefined,
        site_name: siteName.trim() || undefined,
        district: district.trim() || undefined,
      });
      document.cookie = "mineloop_auth_hint=1; Path=/; Max-Age=86400; SameSite=Lax";
      router.push("/dashboard");
      router.refresh();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not create account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#f6f5f1] text-[#181a18]">
      <PublicNav />
      <main id="main-content" className="ml-wrap py-10 sm:py-14">
        <div className="mx-auto grid max-w-4xl grid-cols-1 gap-8 lg:grid-cols-12 lg:items-start">
          <div className="ml-card p-6 sm:p-8 lg:col-span-7">
            <div className="mb-6 space-y-1.5">
              <h1 className="text-2xl font-bold text-[#181a18]">Create quarry workspace account</h1>
              <p className="text-sm text-[#5a5f59]">
                Set up your MineLoop CRM login and optional initial quarry site code.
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
                <label htmlFor="su-name" className="mb-1.5 block text-sm font-semibold">
                  Full name
                </label>
                <input
                  id="su-name"
                  type="text"
                  autoComplete="name"
                  required
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Priya Nair"
                  className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 text-sm"
                />
              </div>

              <div>
                <label htmlFor="su-email" className="mb-1.5 block text-sm font-semibold">
                  Work email
                </label>
                <input
                  id="su-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="admin@quarry.example"
                  className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 text-sm"
                />
              </div>

              <div>
                <label htmlFor="su-password" className="mb-1.5 block text-sm font-semibold">
                  Password
                </label>
                <div className="relative">
                  <input
                    id="su-password"
                    type={showPw ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white pl-3.5 pr-12 text-sm"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    aria-label={showPw ? "Hide password" : "Show password"}
                    className="absolute right-1 top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-md text-[#5a5f59] hover:text-[#181a18]"
                  >
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                <div className="mt-2 flex flex-wrap gap-3 text-xs">
                  <span className={`inline-flex items-center gap-1 ${hasMinLen ? "text-[#1f6b48]" : "text-[#5a5f59]"}`}>
                    <Check className="h-3.5 w-3.5" /> 10+ characters
                  </span>
                  <span className={`inline-flex items-center gap-1 ${hasMixed ? "text-[#1f6b48]" : "text-[#5a5f59]"}`}>
                    <Check className="h-3.5 w-3.5" /> Letters and numbers
                  </span>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <div>
                  <label htmlFor="su-role" className="mb-1.5 block text-sm font-semibold">
                    Role
                  </label>
                  <select
                    id="su-role"
                    value={role}
                    onChange={(e) => setRole(e.target.value)}
                    className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3 text-sm"
                  >
                    <option value="OrgAdmin">Org Admin</option>
                    <option value="PlantOperator">Plant Operator</option>
                    <option value="QALabVerifier">QA / Lab Verifier</option>
                    <option value="DispatchManager">Dispatch Manager</option>
                  </select>
                </div>

                <div>
                  <label htmlFor="su-site-code" className="mb-1.5 block text-sm font-semibold">
                    Site code (optional)
                  </label>
                  <input
                    id="su-site-code"
                    type="text"
                    maxLength={12}
                    value={siteCode}
                    onChange={(e) => setSiteCode(e.target.value.toUpperCase())}
                    placeholder="TN01"
                    className="font-mono-code min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 text-sm uppercase"
                  />
                </div>
              </div>

              {siteCode.trim().length >= 2 && (
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label htmlFor="su-site-name" className="mb-1.5 block text-sm font-semibold">
                      Plant name
                    </label>
                    <input
                      id="su-site-name"
                      type="text"
                      value={siteName}
                      onChange={(e) => setSiteName(e.target.value)}
                      placeholder="Krishnagiri Washing Plant"
                      className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 text-sm"
                    />
                  </div>
                  <div>
                    <label htmlFor="su-district" className="mb-1.5 block text-sm font-semibold">
                      District
                    </label>
                    <input
                      id="su-district"
                      type="text"
                      value={district}
                      onChange={(e) => setDistrict(e.target.value)}
                      placeholder="Krishnagiri"
                      className="min-h-[44px] w-full rounded-lg border border-[#dad6cc] bg-white px-3.5 text-sm"
                    />
                  </div>
                </div>
              )}

              <button type="submit" disabled={submitting} className="ml-btn-primary w-full">
                {submitting ? "Creating workspace..." : "Start quarry workspace"}
              </button>
            </form>

            <p className="mt-5 text-center text-sm text-[#5a5f59]">
              Already registered?{" "}
              <Link href="/login" className="font-semibold text-[#1f5c4d] hover:underline">
                Sign in
              </Link>
            </p>
          </div>

          <aside className="ml-card p-5 space-y-3 lg:col-span-5">
            <div className="flex items-center gap-2 text-[#1f5c4d]">
              <ShieldCheck className="h-5 w-5" />
              <h2 className="text-sm font-bold text-[#181a18]">Built on Neon PostgreSQL</h2>
            </div>
            <p className="text-xs leading-relaxed text-[#5a5f59]">
              Passwords are salted and hashed with PBKDF2-HMAC-SHA256 (600,000 iterations) in
              FastAPI and stored in Neon PostgreSQL. Entering a site code automatically initializes
              your Cement (-C) and Geopolymer (-G) product lines.
            </p>
          </aside>
        </div>
      </main>
    </div>
  );
}
