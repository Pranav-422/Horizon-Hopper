import { NextRequest, NextResponse } from "next/server";

const BACKEND_URL = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";
// LLM-backed planning can take a while; don't hang forever if the backend stalls.
const BACKEND_TIMEOUT_MS = Number(process.env.BACKEND_TIMEOUT_MS ?? 60_000);

function forwardHeaders(request?: NextRequest): Record<string, string> {
  const headers: Record<string, string> = {};
  if (!request) return headers;
  const auth = request.headers.get("authorization");
  if (auth) headers["authorization"] = auth;
  // Pass the real client IP so backend rate limiting is per user, not per proxy.
  // The backend only trusts this when uvicorn runs with --forwarded-allow-ips.
  const clientIp =
    request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ||
    request.headers.get("x-real-ip") ||
    "";
  if (clientIp) headers["x-forwarded-for"] = clientIp;
  return headers;
}

async function forward(path: string, init: RequestInit): Promise<NextResponse> {
  try {
    const response = await fetch(`${BACKEND_URL}${path}`, {
      ...init,
      cache: "no-store",
      signal: AbortSignal.timeout(BACKEND_TIMEOUT_MS),
    });
    const text = await response.text();
    const headers: Record<string, string> = {
      "content-type": response.headers.get("content-type") ?? "application/json",
    };
    const retryAfter = response.headers.get("retry-after");
    if (retryAfter) headers["retry-after"] = retryAfter;
    return new NextResponse(text, { status: response.status, headers });
  } catch (err) {
    const timedOut = err instanceof Error && err.name === "TimeoutError";
    return NextResponse.json(
      { detail: timedOut ? "The planner took too long to respond." : "Backend is unavailable." },
      { status: timedOut ? 504 : 502 },
    );
  }
}

export async function proxyGet(path: string, request?: NextRequest) {
  return forward(path, { headers: forwardHeaders(request) });
}

export async function proxyJson(request: NextRequest, path: string, method = "POST") {
  const body = await request.text();
  return forward(path, {
    method,
    headers: { "content-type": "application/json", ...forwardHeaders(request) },
    body,
  });
}
