"use client";

import { createBrowserClient } from "@supabase/ssr";
import type { SupabaseClient } from "@supabase/supabase-js";

import { publicEnv } from "@/lib/env";

let client: SupabaseClient | null = null;

/** Browser Supabase client. Used only for sign-in; all data goes through the FastAPI backend (spec §2.3). */
export function supabaseBrowser(): SupabaseClient {
  if (!client) {
    const env = publicEnv();
    client = createBrowserClient(env.supabaseUrl, env.supabaseAnonKey);
  }
  return client;
}

/** The current access token (refreshed by supabase-js when close to expiry), or null when signed out. */
export async function accessToken(): Promise<string | null> {
  const { data } = await supabaseBrowser().auth.getSession();
  return data.session?.access_token ?? null;
}
