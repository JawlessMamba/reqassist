import * as React from "react";

import { cn } from "@/lib/utils";

export function Card({
  className,
  interactive,
  ...props
}: React.HTMLAttributes<HTMLDivElement> & { interactive?: boolean }) {
  return (
    <div
      className={cn(
        "rounded-md border border-line bg-surface-1 p-5",
        interactive && "transition-colors duration-150 ease-out hover:border-line-strong",
        className,
      )}
      {...props}
    />
  );
}

export function Skeleton({ className, ...props }: React.HTMLAttributes<HTMLDivElement>) {
  return <div aria-hidden="true" className={cn("skeleton rounded-sm", className)} {...props} />;
}

/** Inline error banner with a Retry action (spec §4.3 error states). */
export function ErrorBanner({
  message,
  onRetry,
  className,
}: {
  message: string;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={cn(
        "flex items-center justify-between gap-4 rounded-md border border-danger/40 bg-danger/8 px-4 py-3 text-small text-fg",
        className,
      )}
    >
      <span>{message}</span>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="shrink-0 rounded-sm px-2 py-1 font-medium text-danger hover:bg-danger/10"
        >
          Retry
        </button>
      )}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
  icon,
  className,
}: {
  title: string;
  description?: React.ReactNode;
  action?: React.ReactNode;
  icon?: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center gap-3 rounded-md border border-dashed border-line-strong px-6 py-14 text-center",
        className,
      )}
    >
      {icon && <div className="text-fg-muted [&_svg]:size-6">{icon}</div>}
      <div className="flex flex-col gap-1">
        <p className="text-large font-medium text-fg">{title}</p>
        {description && <p className="max-w-md text-small text-fg-secondary">{description}</p>}
      </div>
      {action}
    </div>
  );
}
