import type { Metadata } from "next";
import { Suspense } from "react";

import { AuthForm } from "@/components/features/auth/AuthForm";
import { Skeleton } from "@/components/ui/card";

export const metadata: Metadata = { title: "Create account" };

export default function SignupPage() {
  return (
    <>
      <h1 className="mb-1 text-h3 font-semibold">Create your account</h1>
      <p className="mb-6 text-small text-fg-secondary">Free. Your projects are private to your workspace.</p>
      <Suspense fallback={<Skeleton className="h-80 w-full" />}>
        <AuthForm mode="signup" />
      </Suspense>
    </>
  );
}
