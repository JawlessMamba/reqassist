"use client";

import { ChevronRight } from "lucide-react";
import * as React from "react";

import { Badge, type BadgeProps } from "@/components/ui/badge";
import { EmptyState, ErrorBanner, Skeleton } from "@/components/ui/card";
import { errorMessage } from "@/lib/api/client";
import { useRuns } from "@/lib/api/hooks";
import { STAGES, type Run } from "@/lib/api/types";
import { cn, formatDateTime, formatDuration, formatNumber } from "@/lib/utils";

const STATUS_TONE: Record<Run["status"], BadgeProps["tone"]> = {
  queued: "muted",
  running: "accent",
  succeeded: "success",
  failed: "danger",
};

export function HistoryTab({ projectId, currentRunId }: { projectId: string; currentRunId: string | null }) {
  const runs = useRuns(projectId);

  if (runs.isPending) {
    return (
      <div className="flex flex-col gap-2">
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-14 rounded-md" />
        ))}
      </div>
    );
  }
  if (runs.isError)
    return (
      <ErrorBanner message={`Could not load history. ${errorMessage(runs.error)}`} onRetry={() => runs.refetch()} />
    );
  if (runs.data.length === 0)
    return <EmptyState title="No analyses yet" description="Each analysis or refine creates a new version here." />;

  return (
    <ul className="flex flex-col gap-2">
      {runs.data.map((r) => (
        <RunRow key={r.id} run={r} current={r.id === currentRunId} />
      ))}
    </ul>
  );
}

function RunRow({ run: r, current }: { run: Run; current: boolean }) {
  const [open, setOpen] = React.useState(false);
  const tokens = r.tokens_in + r.tokens_out;
  const counts = r.counts ?? {};
  const summary =
    r.mode === "refine"
      ? [
          counts.added != null && `${counts.added} added`,
          counts.updated != null && `${counts.updated} updated`,
          counts.resolved_issues != null && `${counts.resolved_issues} issues resolved`,
        ]
      : [
          counts.requirements != null && `${counts.requirements} requirements`,
          counts.stories != null && `${counts.stories} stories`,
          counts.questions != null && `${counts.questions} questions`,
        ];

  return (
    <li className={cn("rounded-md border bg-surface-1", current ? "border-accent/50" : "border-line")}>
      <button
        type="button"
        onClick={() => setOpen((x) => !x)}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3 text-left"
      >
        <ChevronRight
          className={cn("size-4 text-fg-muted transition-transform", open && "rotate-90")}
          aria-hidden="true"
        />
        <span className="font-mono text-small">v{r.version}</span>
        <Badge tone="neutral">{r.mode === "refine" ? "Refine" : "Analysis"}</Badge>
        <Badge tone={STATUS_TONE[r.status]}>{r.status[0].toUpperCase() + r.status.slice(1)}</Badge>
        {current && <Badge tone="accent">Current</Badge>}
        <span className="flex-1 truncate text-small text-fg-secondary">{summary.filter(Boolean).join(" · ")}</span>
        <span className="font-mono text-caption text-fg-muted">{formatDuration(r.latency_ms)}</span>
        <span className="text-caption text-fg-muted">{formatDateTime(r.created_at)}</span>
      </button>
      {open && (
        <div className="grid gap-4 border-t border-line px-4 py-4 text-small sm:grid-cols-2">
          <dl className="grid grid-cols-[140px_minmax(0,1fr)] gap-y-1.5">
            <dt className="text-fg-secondary">Models</dt>
            <dd className="font-mono text-caption">{r.models.length ? r.models.join(", ") : "–"}</dd>
            <dt className="text-fg-secondary">Provider</dt>
            <dd>{r.provider ?? "–"}</dd>
            <dt className="text-fg-secondary">LLM calls</dt>
            <dd className="font-mono">{r.llm_calls}</dd>
            <dt className="text-fg-secondary">Tokens</dt>
            <dd className="font-mono">
              {formatNumber(tokens)}{" "}
              <span className="text-fg-muted">
                ({formatNumber(r.tokens_in)} in / {formatNumber(r.tokens_out)} out)
              </span>
            </dd>
            <dt className="text-fg-secondary">Schema-valid</dt>
            <dd className="font-mono">
              {counts.schema_valid_first ?? 0} first try · {counts.schema_repaired ?? 0} repaired ·{" "}
              {counts.schema_invalid ?? 0} invalid
            </dd>
            {r.error && (
              <>
                <dt className="text-fg-secondary">Error</dt>
                <dd className="text-danger">{r.error}</dd>
              </>
            )}
          </dl>
          <div className="flex flex-col gap-3">
            <div>
              <p className="mb-1.5 text-caption font-semibold text-fg-secondary uppercase">Stage timings</p>
              <ul className="flex flex-col gap-1">
                {STAGES.filter((s) => r.stage_timings[s.key] != null).map((s) => (
                  <li key={s.key} className="flex justify-between">
                    <span>{s.label}</span>
                    <span className="font-mono text-caption text-fg-muted">
                      {formatDuration(r.stage_timings[s.key])}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
            {Object.keys(r.prompt_versions).length > 0 && (
              <div>
                <p className="mb-1.5 text-caption font-semibold text-fg-secondary uppercase">Prompt versions</p>
                <p className="font-mono text-caption text-fg-secondary">
                  {Object.values(r.prompt_versions).join(", ")}
                </p>
              </div>
            )}
          </div>
        </div>
      )}
    </li>
  );
}
