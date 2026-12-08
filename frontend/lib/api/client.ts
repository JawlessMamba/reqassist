"use client";

import { publicEnv } from "@/lib/env";
import { accessToken } from "@/lib/supabase/client";

/** Error shape from the backend: {"error": {"code", "message", "details"}} (spec §5.2). */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
    public readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export function isApiError(e: unknown, code?: string): e is ApiError {
  return e instanceof ApiError && (code === undefined || e.code === code);
}

export function errorMessage(e: unknown): string {
  if (e instanceof ApiError) return e.message;
  if (e instanceof TypeError) return "Could not reach the server. Check your connection and try again.";
  if (e instanceof Error) return e.message;
  return "Something went wrong.";
}

type Body = Record<string, unknown> | unknown[] | FormData | undefined;

interface Options {
  method?: "GET" | "POST" | "PATCH" | "PUT" | "DELETE";
  body?: Body;
  query?: Record<string, string | number | boolean | null | undefined>;
  signal?: AbortSignal;
}

async function send(path: string, { method = "GET", body, query, signal }: Options): Promise<Response> {
  const url = new URL(`/api/v1${path}`, publicEnv().apiUrl);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  const headers: Record<string, string> = {};
  const token = await accessToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (body instanceof FormData) payload = body;
  else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }
  const res = await fetch(url, { method, headers, body: payload, signal, cache: "no-store" });
  if (!res.ok) throw await toError(res);
  return res;
}

async function toError(res: Response): Promise<ApiError> {
  try {
    const data = (await res.json()) as {
      error?: { code?: string; message?: string; details?: Record<string, unknown> };
    };
    if (data.error?.code) {
      return new ApiError(res.status, data.error.code, data.error.message ?? "Request failed", data.error.details);
    }
  } catch {
    // not JSON
  }
  if (res.status === 401) return new ApiError(401, "UNAUTHORIZED", "Your session has expired. Please sign in again.");
  if (res.status === 429) return new ApiError(429, "RATE_LIMITED", "Too many requests. Wait a moment and try again.");
  return new ApiError(res.status, "HTTP_ERROR", `The server returned an error (${res.status}).`);
}

export async function apiJson<T>(path: string, options: Options = {}): Promise<T> {
  const res = await send(path, options);
  if (res.status === 204) return undefined as T;
  return (await res.json()) as T;
}

/** Downloads a file response (exports) and saves it with the server's filename. */
export async function apiDownload(path: string, options: Options = {}): Promise<string> {
  const res = await send(path, options);
  const disposition = res.headers.get("Content-Disposition") ?? "";
  const match = /filename="?([^";]+)"?/i.exec(disposition);
  const filename = match?.[1] ?? "reqassist-export";
  const blob = await res.blob();
  const href = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = href;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(href), 10_000);
  return filename;
}
