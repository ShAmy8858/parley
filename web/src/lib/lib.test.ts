import { describe, expect, it } from "vitest";

import { checkBasicAuth, constantTimeEqual, MIN_PASSWORD_LENGTH } from "@/lib/basic-auth";
import { cn } from "@/lib/cn";
import { buildCsp } from "@/lib/csp";
import { formatIn, formatPkr, formatPkrShort, formatYears } from "@/lib/format";

const PASSWORD = "correct-horse-battery";
const header = (user: string, password: string) => `Basic ${btoa(`${user}:${password}`)}`;

describe("checkBasicAuth", () => {
  it("allows the right credentials and nothing else", () => {
    expect(checkBasicAuth(header("owner", PASSWORD), "owner", PASSWORD)).toBe("allowed");
    expect(checkBasicAuth(header("owner", "wrong-password-x"), "owner", PASSWORD)).toBe("denied");
    expect(checkBasicAuth(header("someone", PASSWORD), "owner", PASSWORD)).toBe("denied");
    expect(checkBasicAuth(null, "owner", PASSWORD)).toBe("denied");
    expect(checkBasicAuth("Bearer abc", "owner", PASSWORD)).toBe("denied");
    expect(checkBasicAuth("Basic !!!", "owner", PASSWORD)).toBe("denied");
    expect(checkBasicAuth(`Basic ${btoa("no-colon")}`, "owner", PASSWORD)).toBe("denied");
  });

  it("keeps the owner view closed when credentials are missing or weak", () => {
    expect(checkBasicAuth(header("owner", PASSWORD), undefined, PASSWORD)).toBe("disabled");
    expect(checkBasicAuth(header("owner", PASSWORD), "owner", undefined)).toBe("disabled");
    const short = "x".repeat(MIN_PASSWORD_LENGTH - 1);
    expect(checkBasicAuth(header("owner", short), "owner", short)).toBe("disabled");
  });

  it("allows a colon inside the password", () => {
    expect(checkBasicAuth(header("owner", "pass:word:12345"), "owner", "pass:word:12345")).toBe("allowed");
  });

  it("compares strings of different lengths safely", () => {
    expect(constantTimeEqual("abc", "abc")).toBe(true);
    expect(constantTimeEqual("abc", "abcd")).toBe(false);
    expect(constantTimeEqual("", "a")).toBe(false);
  });
});

describe("buildCsp", () => {
  const base = { nonce: "bm9uY2U=", apiUrl: "https://parley-api.onrender.com/", dev: false, https: true };

  it("allows scripts only with the nonce and fetches only to the API", () => {
    const csp = buildCsp(base);
    expect(csp).toContain("script-src 'self' 'nonce-bm9uY2U=' 'strict-dynamic'");
    expect(csp).toContain("connect-src 'self' https://parley-api.onrender.com;");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("object-src 'none'");
    expect(csp).not.toContain("unsafe-eval");
    expect(csp.endsWith("upgrade-insecure-requests")).toBe(true);
  });

  it("loosens only what next dev needs, and never upgrades plain-http local runs", () => {
    const csp = buildCsp({ ...base, apiUrl: "http://localhost:8000", dev: true, https: false });
    expect(csp).toContain("'unsafe-eval'");
    expect(csp).toContain("connect-src 'self' http://localhost:8000 ws:");
    expect(csp).not.toContain("upgrade-insecure-requests");
  });
});

describe("format", () => {
  it("writes rupees as the API does", () => {
    expect(formatPkr(45_000)).toBe("PKR 45,000");
    expect(formatPkr(1_250_000)).toBe("PKR 1,250,000");
    expect(formatPkrShort(980_000)).toBe("PKR 0.98 million");
    expect(formatPkrShort(14_000_000)).toBe("PKR 14.0 million");
    expect(formatPkrShort(60_000)).toBe("PKR 60,000");
  });

  it("writes years and countdowns", () => {
    expect(formatYears(2.34)).toBe("2.3 years");
    expect(formatYears(1)).toBe("1 year");
    expect(formatYears(Number.POSITIVE_INFINITY)).toBe("no payback");
    const now = Date.parse("2026-12-01T09:00:00Z");
    expect(formatIn("2026-12-01T09:00:40Z", now)).toBe("in 40 s");
    expect(formatIn("2026-12-01T09:03:00Z", now)).toBe("in 3 min");
    expect(formatIn("2026-12-01T08:59:00Z", now)).toBe("now");
  });
});

describe("cn", () => {
  it("keeps a theme text size next to a text colour", () => {
    expect(cn("text-h2", "text-ink-2")).toBe("text-h2 text-ink-2");
    expect(cn("text-mono text-ink", "text-dust")).toBe("text-mono text-dust");
  });

  it("lets a later size win over an earlier one", () => {
    expect(cn("text-h2", "text-h3")).toBe("text-h3");
  });
});
