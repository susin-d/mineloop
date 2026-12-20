import { NextResponse } from "next/server";

export function middleware() {
  // Standalone demo mode: login check removed so all pages open directly.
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
