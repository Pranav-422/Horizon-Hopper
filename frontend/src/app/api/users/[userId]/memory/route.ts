import { NextRequest } from "next/server";

import { proxyGet } from "@/lib/proxy";

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ userId: string }> },
) {
  const { userId } = await context.params;
  return proxyGet(`/api/users/${encodeURIComponent(userId)}/memory`, request);
}
