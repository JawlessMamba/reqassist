import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthForm } from "@/components/features/auth/AuthForm";
import { Skeleton } from "@/components/ui/card";

export const metadata: Metadata = { title: "Sign in" };

export default function LoginPage() {
  return (
    <>
      <h1 className="mb-1 text-h3 font-semibold">Sign in</h1>
      <p className="mb-6 text-small text-fg-secondary">Welcome back. Pick up where you left off.</p>
      <Suspense fallback={<Skeleton className="h-72 w-full" />}>
        <AuthForm mode="login" />
      </Suspense>
    </>
  );
}
