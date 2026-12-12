import "@/lib/zod";
import { z } from "zod";

import type { ConversationKey } from "@/features/console/api";

/**
 * The open conversation survives a reload of the tab and nothing longer: sessionStorage is
 * cleared when the tab closes. It holds only the conversation id and its access token.
 */
const STORAGE_KEY = "parley:conversation";

const StoredKey = z.object({ id: z.string().min(1), token: z.string().min(1) });

export function loadConversation(): ConversationKey | null {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEY);
    const parsed = StoredKey.safeParse(raw ? JSON.parse(raw) : null);
    return parsed.success ? parsed.data : null;
  } catch {
    // Storage can be disabled (private modes, strict settings): start fresh instead.
    return null;
  }
}

export function saveConversation(key: ConversationKey): void {
  try {
    window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(key));
  } catch {
    // Without storage the conversation still works; it just will not survive a reload.
  }
}

export function clearConversation(): void {
  try {
    window.sessionStorage.removeItem(STORAGE_KEY);
  } catch {
    // Nothing stored, nothing to clear.
  }
}
