"use client";

import { X } from "lucide-react";
import { Dialog as D } from "radix-ui";
import * as React from "react";

import { cn } from "@/lib/utils";

export const Dialog = D.Root;
export const DialogTrigger = D.Trigger;
export const DialogClose = D.Close;

export function DialogContent({
  className,
  children,
  title,
  description,
  ...props
}: Omit<React.ComponentProps<typeof D.Content>, "title"> & { title: string; description?: React.ReactNode }) {
  return (
    <D.Portal>
      <D.Overlay className="fixed inset-0 z-50 bg-bg/70 backdrop-blur-[2px] data-[state=open]:animate-fade" />
      <D.Content
        className={cn(
          "fixed top-1/2 left-1/2 z-50 flex max-h-[90vh] w-[calc(100vw-32px)] max-w-lg -translate-x-1/2 -translate-y-1/2 flex-col gap-5 overflow-y-auto rounded-lg border border-line bg-surface-1 p-6 shadow-pop data-[state=open]:animate-fade",
          className,
        )}
        {...props}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex flex-col gap-1">
            <D.Title className="text-h3 font-semibold text-fg">{title}</D.Title>
            {description ? (
              <D.Description className="text-small text-fg-secondary">{description}</D.Description>
            ) : (
              <D.Description className="sr-only">{title}</D.Description>
            )}
          </div>
          <D.Close
            className="-mt-1 -mr-2 rounded-sm p-1.5 text-fg-muted hover:bg-surface-2 hover:text-fg"
            aria-label="Close"
          >
            <X className="size-4" />
          </D.Close>
        </div>
        {children}
      </D.Content>
    </D.Portal>
  );
}

export function DialogFooter({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("flex flex-col-reverse gap-2 sm:flex-row sm:justify-end", className)} {...props} />;
}

/** Right-side drawer (420px) for requirement/story details (spec §4.1); a full-width sheet on mobile. */
export function SheetContent({
  className,
  children,
  title,
  description,
  ...props
}: Omit<React.ComponentProps<typeof D.Content>, "title"> & { title: React.ReactNode; description?: React.ReactNode }) {
  return (
    <D.Portal>
      <D.Overlay className="fixed inset-0 z-40 bg-bg/40 data-[state=open]:animate-fade md:bg-transparent" />
      <D.Content
        className={cn(
          "fixed inset-y-0 right-0 z-50 flex w-full flex-col border-l border-line bg-surface-1 shadow-pop data-[state=open]:animate-slide-in md:w-drawer",
          className,
        )}
        {...props}
      >
        <div className="flex h-topbar shrink-0 items-center justify-between gap-3 border-b border-line px-5">
          <D.Title className="flex min-w-0 items-center gap-2 text-body font-semibold text-fg">{title}</D.Title>
          <D.Description className="sr-only">{description ?? "Details"}</D.Description>
          <D.Close className="rounded-sm p-1.5 text-fg-muted hover:bg-surface-2 hover:text-fg" aria-label="Close panel">
            <X className="size-4" />
          </D.Close>
        </div>
        <div className="flex-1 overflow-y-auto px-5 py-5">{children}</div>
      </D.Content>
    </D.Portal>
  );
}
