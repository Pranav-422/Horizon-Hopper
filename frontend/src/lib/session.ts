import type { ServiceMode, UserProfile } from "./types";

type Session = {user: UserProfile; serviceMode: ServiceMode};
const SESSION = "hopper.session";
const TOKEN = "hopper.token";

export function readSession(): Session | null {
  if (typeof window === "undefined") return null;
  try {
    const data = JSON.parse(sessionStorage.getItem(SESSION) ?? "null");
    return data?.user?.id && sessionStorage.getItem(TOKEN) ? data : null;
  } catch {
    return null;
  }
}

export function writeSession(value: Session) {
  sessionStorage.setItem(SESSION, JSON.stringify(value));
}

export function clearSession() {
  sessionStorage.removeItem(SESSION);
  sessionStorage.removeItem(TOKEN);
}

export async function api<T>(path: string, body?: unknown, method = body ? "POST" : "GET"): Promise<T> {
  const token = sessionStorage.getItem(TOKEN);
  const res = await fetch(path, {
    method, cache: "no-store",
    headers: {
      "Content-Type": "application/json",
      ...(token ? {Authorization: "Bearer " + token} : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    if (res.status === 401 && !path.startsWith("/api/auth/")) {
      clearSession();
      window.location.replace("/");
    }
    throw new Error("Request failed (" + res.status + ")");
  }
  const data = await res.json();
  if (data.token) sessionStorage.setItem(TOKEN, data.token);
  return data;
}
