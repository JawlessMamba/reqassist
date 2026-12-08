"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import * as React from "react";
import { Toaster } from "sonner";

import { isApiError } from "@/lib/api/client";

import { TooltipProvider } from "./ui/misc";

export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = React.useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 15_000,
            refetchOnWindowFocus: false,
            // Never retry 4xx (not found, auth, validation); retry network/5xx once.
            retry: (count, e) => !(isApiError(e) && e.status < 500) && count < 1,
          },
        },
      }),
  );
  return (
    <QueryClientProvider client={client}>
      <TooltipProvider>{children}</TooltipProvider>
      <Toaster
        position="bottom-right"
        theme="dark"
        toastOptions={{
          classNames: {
            toast: "!bg-surface-3 !border !border-line !text-fg !rounded-md !shadow-pop !text-small",
            description: "!text-fg-secondary",
            error: "!border-danger/50",
            success: "!border-success/40",
          },
        }}
      />
    </QueryClientProvider>
  );
}
