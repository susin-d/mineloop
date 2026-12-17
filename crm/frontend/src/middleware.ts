import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

const PROTECTED_PREFIXES = ["/operator", "/admin", "/dashboard", "/batches", "/blocks", "/dispatch", "/hubs", "/settings"];

export function middleware(request: NextRequest) {
  const { pathname } = request.nextUrl;
  const isProtected = PROTECTED_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`)
  );

  if (!isProtected) {
    return NextResponse.next();
  }

  const hasSession =
    Boolean(request.cookies.get("mineloop_session")?.value) ||
    Boolean(request.cookies.get("mineloop_auth_hint")?.value);

  if (!hasSession) {
    const loginUrl = new URL("/login", request.url);
    loginUrl.searchParams.set("next", pathname);
    return NextResponse.redirect(loginUrl);
  }

  return NextResponse.next();
}

export const config = {
  matcher: [
    "/operator/:path*",
    "/admin/:path*",
    "/dashboard/:path*",
    "/batches/:path*",
    "/blocks/:path*",
    "/dispatch/:path*",
    "/hubs/:path*",
    "/settings/:path*",
  ],
};
