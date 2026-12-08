"use client";

import { Check, X } from "lucide-react";
import * as React from "react";

import { Button } from "@/components/ui/button";
import { STAGES, type Run } from "@/lib/api/types";
import { cn, formatDuration } from "@/lib/utils";

function useElapsed(startIso: string | null | undefined, running: boolean): number {
  const [now, setNow] = React.useState(() => Date.now());
  React.useEffect(() => {
    if (!running) return;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);
  if (!startIso) return 0;
  return Math.max(0, now - new Date(startIso).getTime());
}

/** Vertical six-stage stepper (spec §4.1): the current stage pulses orange; finished stages get a green check;
 * a failed run stops at the failed stage with the reason and Try again. */
export function AnalysisProgress({
  run,
  onRetry,
  onDismiss,
  retrying,
}: {
  run: Run;
  onRetry: () => void;
  onDismiss: () => void;
  retrying?: boolean;
}) {
  const running = run.status === "queued" || run.status === "running";
  const failed = run.status === "failed";
  const elapsed = useElapsed(run.started_at ?? run.created_at, running);
  const currentIndex = Math.max(
    0,
    STAGES.findIndex((s) => s.key === run.stage),
  );
  const current = STAGES[currentIndex];

  return (
    <section
      aria-label="Analysis progress"
      className={cn("rounded-md border bg-surface-1 p-5", failed ? "border-danger/50" : "border-line")}
    >
      <div className="mb-4 flex items-start justify-between gap-4">
        <div>
          <h2 className="text-body font-semibold">
            {failed
              ? "Analysis failed"
              : run.status === "queued"
                ? "Starting analysis…"
                : `${run.mode === "refine" ? "Refining" : "Analyzing"} · version ${run.version}`}
          </h2>
          {/* Announced to screen readers as stages change. */}
          <p className="text-small text-fg-secondary" aria-live="polite">
            {failed
              ? `Stopped at “${current.label}”.`
              : run.status === "queued"
                ? "Waiting for a worker."
                : `${current.label}…`}
          </p>
        </div>
        <span className="font-mono text-small text-fg-muted" aria-label="Elapsed time">
          {formatDuration(failed ? run.latency_ms : elapsed)}
        </span>
      </div>

      <ol className="flex flex-col gap-0.5">
        {STAGES.map((s, i) => {
          const state =
            run.status === "queued"
              ? "pending"
              : i < currentIndex
                ? "done"
                : i === currentIndex
                  ? failed
                    ? "failed"
                    : "current"
                  : "pending";
          const ms = run.stage_timings?.[s.key];
          return (
            <li
              key={s.key}
              className="flex items-center gap-3 py-1.5"
              aria-current={state === "current" ? "step" : undefined}
            >
              <span
                className={cn(
                  "flex size-5 shrink-0 items-center justify-center rounded-full border text-caption",
                  state === "done" && "border-success bg-success/15 text-success",
                  state === "current" && "animate-pulse-accent border-accent bg-accent-subtle",
                  state === "failed" && "border-danger bg-danger/15 text-danger",
                  state === "pending" && "border-line-strong",
                )}
                aria-hidden="true"
              >
                {state === "done" && <Check className="size-3" />}
                {state === "failed" && <X className="size-3" />}
                {state === "current" && <span className="size-1.5 rounded-full bg-accent" />}
              </span>
              <span
                className={cn(
                  "flex-1 text-small",
                  state === "pending" ? "text-fg-muted" : state === "failed" ? "text-danger" : "text-fg",
                )}
              >
                {s.label}
                <span className="sr-only">
                  {state === "done"
                    ? " (done)"
                    : state === "current"
                      ? " (in progress)"
                      : state === "failed"
                        ? " (failed)"
                        : ""}
                </span>
              </span>
              {state === "done" && ms != null && (
                <span className="font-mono text-caption text-fg-muted">{formatDuration(ms)}</span>
              )}
            </li>
          );
        })}
      </ol>

      {failed && (
        <div className="mt-4 flex flex-col gap-3 border-t border-line pt-4">
          <p className="text-small text-fg" role="alert">
            {run.error ?? "The analysis did not finish."}{" "}
            <span className="text-fg-secondary">The last good version is still shown below.</span>
          </p>
          <div className="flex gap-2">
            <Button size="sm" variant="primary" onClick={onRetry} loading={retrying}>
              Try again
            </Button>
            <Button size="sm" variant="ghost" onClick={onDismiss}>
              Dismiss
            </Button>
          </div>
        </div>
      )}
    </section>
  );
}
