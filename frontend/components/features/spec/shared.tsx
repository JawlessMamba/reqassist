"use client";

import { Check, Plus, X } from "lucide-react";
import * as React from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";
import type { Criterion, ReviewStatus } from "@/lib/api/types";
import { cn } from "@/lib/utils";

/** Calls `save` 1 s after the last change (US-15). Returns the save state for a small indicator. */
export type SaveState = "idle" | "pending" | "saving" | "saved" | "error";

export function useAutosave<T>(value: T, save: (v: T) => Promise<unknown>, enabled = true, delay = 1000) {
  const serialized = JSON.stringify(value);
  const [baseline, setBaseline] = React.useState(serialized);
  const [status, setStatus] = React.useState<"idle" | "saving" | "saved" | "error">("idle");
  const onSave = React.useEffectEvent((v: T) => save(v));
  const dirty = serialized !== baseline;

  React.useEffect(() => {
    if (!enabled || !dirty) return;
    const t = setTimeout(() => {
      setStatus("saving");
      onSave(JSON.parse(serialized) as T).then(
        () => {
          setBaseline(serialized);
          setStatus("saved");
        },
        () => setStatus("error"),
      );
    }, delay);
    return () => clearTimeout(t);
  }, [serialized, dirty, enabled, delay]);

  const state: SaveState = dirty && status !== "saving" && status !== "error" ? "pending" : status;
  return { state };
}

export function SaveIndicator({ state }: { state: SaveState }) {
  return (
    <span className="flex items-center gap-1.5 text-caption text-fg-muted" aria-live="polite">
      {state === "saving" || state === "pending" ? (
        <>
          <Spinner className="size-3" /> Saving…
        </>
      ) : state === "saved" ? (
        <>
          <Check className="size-3 text-success" /> Saved
        </>
      ) : state === "error" ? (
        <span className="text-danger">Not saved</span>
      ) : null}
    </span>
  );
}

export function ReviewBadge({ status }: { status: ReviewStatus }) {
  if (status === "approved") return <Badge tone="success">Approved</Badge>;
  if (status === "rejected") return <Badge tone="danger">Rejected</Badge>;
  return <Badge tone="muted">Draft</Badge>;
}

/** Approve / reject toggles. Clicking the active state again returns the item to draft. */
export function ReviewButtons({
  status,
  onChange,
  size = "sm",
}: {
  status: ReviewStatus;
  onChange: (s: ReviewStatus) => void;
  size?: "sm" | "icon";
}) {
  const icon = size === "icon";
  return (
    <div className="flex items-center gap-1" role="group" aria-label="Review">
      <Button
        size={icon ? "icon" : "sm"}
        variant="ghost"
        aria-pressed={status === "approved"}
        aria-label="Approve"
        className={cn(status === "approved" && "bg-success/12 text-success hover:bg-success/20 hover:text-success")}
        onClick={(e) => {
          e.stopPropagation();
          onChange(status === "approved" ? "draft" : "approved");
        }}
      >
        <Check />
        {!icon && "Approve"}
      </Button>
      <Button
        size={icon ? "icon" : "sm"}
        variant="ghost"
        aria-pressed={status === "rejected"}
        aria-label="Reject"
        className={cn(status === "rejected" && "bg-danger/12 text-danger hover:bg-danger/20 hover:text-danger")}
        onClick={(e) => {
          e.stopPropagation();
          onChange(status === "rejected" ? "draft" : "rejected");
        }}
      >
        <X />
        {!icon && "Reject"}
      </Button>
    </div>
  );
}

/** Given / When / Then editor (2–5 criteria per story is the target; the API allows up to 10). */
export function CriteriaEditor({ value, onChange }: { value: Criterion[]; onChange: (v: Criterion[]) => void }) {
  const update = (i: number, key: keyof Criterion, text: string) =>
    onChange(value.map((c, j) => (j === i ? { ...c, [key]: text } : c)));
  return (
    <div className="flex flex-col gap-2">
      {value.length === 0 && <p className="text-small text-fg-muted">No acceptance criteria yet.</p>}
      <ol className="flex flex-col gap-2">
        {value.map((c, i) => (
          <li key={i} className="group relative rounded-sm border border-line bg-surface-2 p-2.5">
            {(["given", "when", "then"] as const).map((k) => (
              <div key={k} className="grid grid-cols-[52px_minmax(0,1fr)] items-start gap-2">
                <span className="pt-1.5 font-mono text-caption font-medium text-fg-muted uppercase">{k}</span>
                <Textarea
                  aria-label={`Criterion ${i + 1} ${k}`}
                  value={c[k]}
                  rows={1}
                  maxLength={600}
                  onChange={(e) => update(i, k, e.target.value)}
                  className="autosize min-h-8 resize-none border-transparent bg-transparent px-1.5 py-1 text-small hover:border-line focus-visible:bg-surface-1"
                />
              </div>
            ))}
            <button
              type="button"
              aria-label={`Remove criterion ${i + 1}`}
              onClick={() => onChange(value.filter((_, j) => j !== i))}
              className="absolute top-1.5 right-1.5 rounded-sm p-1 text-fg-muted opacity-0 group-focus-within:opacity-100 group-hover:opacity-100 hover:bg-surface-3 hover:text-fg"
            >
              <X className="size-3.5" />
            </button>
          </li>
        ))}
      </ol>
      {value.length < 10 && (
        <Button
          size="sm"
          variant="ghost"
          className="self-start"
          onClick={() => onChange([...value, { given: "", when: "", then: "" }])}
        >
          <Plus /> Add criterion
        </Button>
      )}
    </div>
  );
}

/** Only complete criteria are sent to the API (each part is required there). */
export function completeCriteria(list: Criterion[]): Criterion[] {
  return list
    .map((c) => ({ given: c.given.trim(), when: c.when.trim(), then: c.then.trim() }))
    .filter((c) => c.given && c.when && c.then);
}
