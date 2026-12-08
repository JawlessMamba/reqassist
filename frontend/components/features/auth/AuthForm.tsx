"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { MailCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { ErrorBanner } from "@/components/ui/card";
import { Field, Input } from "@/components/ui/input";
import { isConfigured } from "@/lib/env";
import { supabaseBrowser } from "@/lib/supabase/client";

const loginSchema = z.object({
  email: z.email("Enter a valid email address"),
  password: z.string().min(1, "Enter your password"),
});

const signupSchema = z.object({
  fullName: z.string().trim().max(120).optional(),
  email: z.email("Enter a valid email address"),
  password: z.string().min(8, "Use at least 8 characters"),
});

type Values = { email: string; password: string; fullName?: string };

const OAUTH_ERRORS: Record<string, string> = {
  access_denied: "Google sign-in was cancelled.",
  oauth_failed: "Google sign-in failed. Please try again.",
  auth_callback: "The sign-in link is invalid or has expired. Please sign in again.",
};

/** Only same-site relative paths are allowed as redirect targets. */
export function safeNext(next: string | null): string {
  return next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/\\") ? next : "/projects";
}

export function AuthForm({ mode }: { mode: "login" | "signup" }) {
  const router = useRouter();
  const params = useSearchParams();
  const next = safeNext(params.get("next"));
  const [error, setError] = React.useState<React.ReactNode>(() => OAUTH_ERRORS[params.get("error") ?? ""] ?? null);
  const [sentTo, setSentTo] = React.useState<string | null>(null);
  const [googleLoading, setGoogleLoading] = React.useState(false);

  const form = useForm<Values>({
    resolver: zodResolver(mode === "login" ? loginSchema : signupSchema),
    defaultValues: { email: "", password: "", fullName: "" },
  });
  const { errors, isSubmitting } = form.formState;

  if (!isConfigured()) {
    return (
      <ErrorBanner message="Sign-in is not configured yet: set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_ANON_KEY in frontend/.env.local, then restart the dev server." />
    );
  }

  const callbackUrl = () => `${window.location.origin}/auth/callback?next=${encodeURIComponent(next)}`;

  async function onSubmit(values: Values) {
    setError(null);
    const supabase = supabaseBrowser();
    if (mode === "login") {
      const { error: err } = await supabase.auth.signInWithPassword({ email: values.email, password: values.password });
      if (err) {
        setError(
          err.message.toLowerCase().includes("email not confirmed")
            ? "Confirm your email first: open the link we sent you."
            : "Wrong email or password.",
        );
        return;
      }
      router.replace(next);
      router.refresh();
      return;
    }
    const { data, error: err } = await supabase.auth.signUp({
      email: values.email,
      password: values.password,
      options: { data: { full_name: values.fullName || undefined }, emailRedirectTo: callbackUrl() },
    });
    // With email confirmation on, Supabase returns a user with no identities for an existing email.
    const exists =
      (err && /already registered|already exists/i.test(err.message)) ||
      (data.user && (data.user.identities?.length ?? 0) === 0);
    if (exists) {
      setError(
        <>
          Account already exists.{" "}
          <Link
            href={`/login?next=${encodeURIComponent(next)}`}
            className="font-medium text-accent underline-offset-2 hover:underline"
          >
            Sign in instead
          </Link>
        </>,
      );
      return;
    }
    if (err) {
      setError(err.message);
      return;
    }
    if (data.session) {
      router.replace(next);
      router.refresh();
    } else {
      setSentTo(values.email);
    }
  }

  async function google() {
    setError(null);
    setGoogleLoading(true);
    const { error: err } = await supabaseBrowser().auth.signInWithOAuth({
      provider: "google",
      options: { redirectTo: callbackUrl() },
    });
    if (err) {
      setGoogleLoading(false);
      setError(OAUTH_ERRORS.oauth_failed);
    }
  }

  if (sentTo) {
    return (
      <div className="flex flex-col items-center gap-3 text-center" role="status">
        <MailCheck className="size-8 text-accent" aria-hidden="true" />
        <p className="text-large font-medium">Check your email</p>
        <p className="text-small text-fg-secondary">
          We sent a confirmation link to <span className="text-fg">{sentTo}</span>. Open it to finish creating your
          account.
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <Button type="button" variant="secondary" onClick={google} loading={googleLoading} className="w-full">
        <GoogleIcon /> Continue with Google
      </Button>
      <div className="flex items-center gap-3 text-caption text-fg-muted">
        <span className="h-px flex-1 bg-line" /> or <span className="h-px flex-1 bg-line" />
      </div>
      <form className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
        {mode === "signup" && (
          <Field id="fullName" label="Full name (optional)" error={errors.fullName?.message}>
            <Input id="fullName" autoComplete="name" {...form.register("fullName")} />
          </Field>
        )}
        <Field id="email" label="Email" error={errors.email?.message}>
          <Input
            id="email"
            type="email"
            autoComplete="email"
            aria-invalid={Boolean(errors.email)}
            aria-describedby={errors.email ? "email-error" : undefined}
            {...form.register("email")}
          />
        </Field>
        <Field
          id="password"
          label="Password"
          error={errors.password?.message}
          hint={mode === "signup" ? "At least 8 characters." : undefined}
        >
          <Input
            id="password"
            type="password"
            autoComplete={mode === "signup" ? "new-password" : "current-password"}
            aria-invalid={Boolean(errors.password)}
            aria-describedby={errors.password ? "password-error" : undefined}
            {...form.register("password")}
          />
        </Field>
        {error && (
          <p role="alert" className="rounded-sm border border-danger/40 bg-danger/8 px-3 py-2 text-small text-fg">
            {error}
          </p>
        )}
        <Button type="submit" variant="primary" loading={isSubmitting} className="w-full">
          {mode === "login" ? "Sign in" : "Create account"}
        </Button>
      </form>
      <p className="text-center text-small text-fg-secondary">
        {mode === "login" ? (
          <>
            New to ReqAssist?{" "}
            <Link href={`/signup?next=${encodeURIComponent(next)}`} className="font-medium text-accent hover:underline">
              Create an account
            </Link>
          </>
        ) : (
          <>
            Already have an account?{" "}
            <Link href={`/login?next=${encodeURIComponent(next)}`} className="font-medium text-accent hover:underline">
              Sign in
            </Link>
          </>
        )}
      </p>
    </div>
  );
}

function GoogleIcon() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.5 12.3c0-.8-.1-1.6-.2-2.3H12v4.4h6.5a5.6 5.6 0 0 1-2.4 3.6v3h3.9c2.3-2.1 3.5-5.2 3.5-8.7z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.2 0 6-1.1 8-2.9l-3.9-3c-1.1.7-2.5 1.2-4.1 1.2-3.1 0-5.8-2.1-6.7-5H1.3v3.1A12 12 0 0 0 12 24z"
      />
      <path fill="#FBBC05" d="M5.3 14.3a7.2 7.2 0 0 1 0-4.6V6.6h-4a12 12 0 0 0 0 10.8l4-3.1z" />
      <path fill="#EA4335" d="M12 4.8c1.8 0 3.3.6 4.6 1.8l3.4-3.4A12 12 0 0 0 1.3 6.6l4 3.1c.9-2.9 3.6-4.9 6.7-4.9z" />
    </svg>
  );
}
