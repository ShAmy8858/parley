import "server-only";

import "@/lib/zod";
import { z } from "zod";

import { publicEnv } from "@/config/env";

/**
 * Server-only settings for the owner view. When ADMIN_TOKEN is missing the owner view says
 * it is not configured instead of failing.
 */
const ServerEnv = z.object({
  apiUrl: z.url(),
  adminToken: z.string().min(24).optional(),
});

export const serverEnv = ServerEnv.parse({
  apiUrl: process.env.PARLEY_API_URL ?? publicEnv.apiUrl,
  adminToken: process.env.ADMIN_TOKEN || undefined,
});
