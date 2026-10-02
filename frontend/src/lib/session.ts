"use client";

import type { ServiceMode, UserProfile } from "@/lib/types";

const SESSION_KEY = "horizon-hopper-session";
const TOKEN_KEY = "horizon-hopper-token";

export type SessionData = {
  serviceMode: ServiceMode;
  user: UserProfile;
};

// ── Session (user profile + service mode) ────────────────────

export function readSession(): SessionData | null {
  if (typeof window === "undefined") {
    return null;
  }
  const raw = window.localStorage.getItem(SESSION_KEY);
  if (!raw) {
    return null;
  }
  try {
    return JSON.parse(raw) as SessionData;
  } catch {
    return null;
  }
}

export function writeSession(data: SessionData) {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(SESSION_KEY, JSON.stringify(data));
}

export function clearSession() {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(SESSION_KEY);
  window.localStorage.removeItem(TOKEN_KEY);
}

// ── JWT Token ────────────────────────────────────────────────

export function saveToken(token: string) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(TOKEN_KEY, token);
}

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return window.localStorage.getItem(TOKEN_KEY);
}

export function getAuthHeaders(): Record<string, string> {
  const token = getToken();
  if (token) {
    return { Authorization: `Bearer ${token}` };
  }
  return {};
}

// ── API helpers ──────────────────────────────────────────────

/** fetch() with the auth header attached; an expired/invalid token logs the user out. */
export async function apiFetch(input: string, init: RequestInit = {}): Promise<Response> {
  const res = await fetch(input, {
    ...init,
    headers: { ...(init.headers as Record<string, string> | undefined), ...getAuthHeaders() },
  });
  if (res.status === 401 && getToken() && typeof window !== "undefined") {
    clearSession();
    window.location.href = "/";
  }
  return res;
}

/** Turn a non-2xx API response into a user-facing message. */
export async function readApiError(res: Response, fallback: string): Promise<string> {
  if (res.status === 429) return "Too many requests — please wait a minute and try again.";
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      const field = data.detail[0].loc?.slice(-1)[0];
      return field ? `${field}: ${data.detail[0].msg}` : data.detail[0].msg;
    }
  } catch {
    /* non-JSON body */
  }
  return fallback;
}
