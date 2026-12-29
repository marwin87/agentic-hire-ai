// Server-only helpers for the route handlers that proxy to the FastAPI backend.
import { cookies } from "next/headers";
import { NextResponse } from "next/server";
import {
  ACCESS_TOKEN_COOKIE,
  API_URL,
  AUTH_COOKIE_OPTIONS,
  REFRESH_TOKEN_COOKIE,
  REFRESH_TOKEN_MAX_AGE_SECONDS,
} from "@/lib/api";

interface Tokens {
  access_token: string;
  refresh_token?: string;
  expires_in: number;
}

export async function getAccessToken(): Promise<string | undefined> {
  return (await cookies()).get(ACCESS_TOKEN_COOKIE)?.value;
}

export const unauthorized = () => NextResponse.json({ error: "unauthorized" }, { status: 401 });

const unreachable = () => NextResponse.json({ error: "backend_unreachable" }, { status: 503 });

async function passThrough(upstream: Response): Promise<NextResponse> {
  if (upstream.status === 204) return new NextResponse(null, { status: 204 });
  const data = await upstream.json().catch(() => ({ error: "upstream_error" }));
  return NextResponse.json(data, { status: upstream.status });
}

/** Forward a request of the signed-in user and relay the backend's answer. */
export async function proxyWithAuth(path: string, init: RequestInit = {}): Promise<NextResponse> {
  const token = await getAccessToken();
  if (!token) return unauthorized();

  try {
    const upstream = await fetch(`${API_URL}${path}`, {
      cache: "no-store",
      ...init,
      headers: { Authorization: `Bearer ${token}` },
    });
    return await passThrough(upstream);
  } catch {
    return unreachable();
  }
}

export function setAuthCookies(response: NextResponse, tokens: Tokens): void {
  response.cookies.set(ACCESS_TOKEN_COOKIE, tokens.access_token, {
    ...AUTH_COOKIE_OPTIONS,
    maxAge: tokens.expires_in,
  });
  if (tokens.refresh_token) {
    response.cookies.set(REFRESH_TOKEN_COOKIE, tokens.refresh_token, {
      ...AUTH_COOKIE_OPTIONS,
      maxAge: REFRESH_TOKEN_MAX_AGE_SECONDS,
    });
  }
}

/** Send credentials to the backend and, if accepted, store the tokens in cookies. */
export async function requestTokens(path: string, body: unknown): Promise<NextResponse> {
  try {
    const upstream = await fetch(`${API_URL}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    if (!upstream.ok) return await passThrough(upstream);

    const response = NextResponse.json({ success: true });
    setAuthCookies(response, await upstream.json());
    return response;
  } catch {
    return unreachable();
  }
}
