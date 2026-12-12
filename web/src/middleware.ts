import { NextResponse, type NextRequest } from "next/server";

import { checkBasicAuth } from "@/lib/basic-auth";
import { buildCsp } from "@/lib/csp";

const OWNER_REALM = 'Basic realm="Parley owner view", charset="UTF-8"';

export function middleware(request: NextRequest) {
  if (request.nextUrl.pathname === "/admin" || request.nextUrl.pathname.startsWith("/admin/")) {
    const result = checkBasicAuth(
      request.headers.get("authorization"),
      process.env.ADMIN_USER,
      process.env.ADMIN_PASSWORD,
    );
    if (result === "disabled") {
      return new NextResponse("Not found", { status: 404, headers: { "Cache-Control": "no-store" } });
    }
    if (result === "denied") {
      return new NextResponse("Sign in to open the owner view.", {
        status: 401,
        headers: { "WWW-Authenticate": OWNER_REALM, "Cache-Control": "no-store" },
      });
    }
  }

  const nonce = btoa(crypto.randomUUID());
  const csp = buildCsp({
    nonce,
    apiUrl: process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000",
    dev: process.env.NODE_ENV === "development",
    https: (process.env.NEXT_PUBLIC_SITE_URL ?? "").startsWith("https://"),
  });
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export const config = {
  // Every page, including prefetches (an owner-view prefetch must not skip the password).
  matcher: [
    "/((?!_next/static|_next/image|favicon.ico|icon.svg|apple-icon.png|icon-192.png|icon-512.png|opengraph-image.png|twitter-image.png|robots.txt|sitemap.xml|manifest.webmanifest).*)",
  ],
};
