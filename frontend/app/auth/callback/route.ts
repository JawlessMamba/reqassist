import { NextResponse, type NextRequest } from "next/server";

import { supabaseServer } from "@/lib/supabase/server";

/** OAuth and email-confirmation landing: exchange the one-time code for a session cookie. */
export async function GET(request: NextRequest) {
  const url = request.nextUrl;
  const raw = url.searchParams.get("next");
  const next = raw && raw.startsWith("/") && !raw.startsWith("//") && !raw.startsWith("/\\") ? raw : "/projects";
  const login = new URL("/login", url.origin);

  const providerError = url.searchParams.get("error");
  if (providerError) {
    login.searchParams.set("error", providerError === "access_denied" ? "access_denied" : "oauth_failed");
    return NextResponse.redirect(login);
  }

  const code = url.searchParams.get("code");
  if (code) {
    const supabase = await supabaseServer();
    const { error } = await supabase.auth.exchangeCodeForSession(code);
    if (!error) return NextResponse.redirect(new URL(next, url.origin));
  }
  login.searchParams.set("error", "auth_callback");
  return NextResponse.redirect(login);
}
