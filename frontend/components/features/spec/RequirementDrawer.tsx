"use client";

import { Info, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { Dialog as D } from "radix-ui";
import * as React from "react";
import { toast } from "sonner";

import { Badge, PriorityBadge, TypeBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SheetContent } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { errorMessage, isApiError } from "@/lib/api/client";
import { useDeleteRequirement, useRegenerateStories, useUpdateRequirement } from "@/lib/api/hooks";
import {
  NFR_CATEGORIES,
  PRIORITY_LABEL,
  TYPE_LABEL,
  type Criterion,
  type NfrCategory,
  type Priority,
  type Requirement,
  type RequirementType,
  type Story,
} from "@/lib/api/types";

import { CriteriaEditor, ReviewBadge, ReviewButtons, SaveIndicator, completeCriteria, useAutosave } from "./shared";

export function RequirementDrawer({
  projectId,
  requirement,
  stories,
  onClose,
  onOpenStory,
  locked,
}: {
  projectId: string;
  requirement: Requirement | null;
  stories: Story[];
  onClose: () => void;
  onOpenStory?: (id: string) => void;
  locked: boolean;
}) {
  return (
    <D.Root open={requirement !== null} onOpenChange={(o) => !o && onClose()}>
      {requirement && (
        <SheetContent
          title={
            <>
              <span className="font-mono text-small text-fg-secondary">{requirement.code}</span>
              <span className="truncate">{requirement.title || "Requirement"}</span>
            </>
          }
          description={`Details of requirement ${requirement.code}`}
        >
          {/* Keyed by id: the editor's local state starts fresh for each requirement. */}
          <RequirementEditor
            key={requirement.id}
            projectId={projectId}
            requirement={requirement}
            stories={stories.filter((s) => s.requirement_id === requirement.id)}
            onDeleted={onClose}
            onOpenStory={onOpenStory}
            locked={locked}
          />
        </SheetContent>
      )}
    </D.Root>
  );
}

interface Form {
  title: string;
  statement: string;
  rationale: string;
  type: RequirementType;
  nfr_category: NfrCategory | null;
  priority: Priority;
  acceptance_criteria: Criterion[];
}

function RequirementEditor({
  projectId,
  requirement: r,
  stories,
  onDeleted,
  onOpenStory,
  locked,
}: {
  projectId: string;
  requirement: Requirement;
  stories: Story[];
  onDeleted: () => void;
  onOpenStory?: (id: string) => void;
  locked: boolean;
}) {
  const update = useUpdateRequirement(projectId);
  const del = useDeleteRequirement(projectId);
  const regen = useRegenerateStories(projectId);
  const [form, setForm] = React.useState<Form>({
    title: r.title,
    statement: r.statement,
    rationale: r.rationale ?? "",
    type: r.type,
    nfr_category: r.nfr_category,
    priority: r.priority,
    acceptance_criteria: r.acceptance_criteria,
  });

  const valid = form.title.trim().length > 0 && form.statement.trim().length > 0;
  const { state } = useAutosave(
    form,
    (f) =>
      update.mutateAsync({
        id: r.id,
        body: {
          title: f.title.trim(),
          statement: f.statement.trim(),
          rationale: f.rationale.trim() || null,
          type: f.type,
          nfr_category: f.type === "non_functional" ? f.nfr_category : null,
          priority: f.priority,
          acceptance_criteria: completeCriteria(f.acceptance_criteria),
        },
      }),
    valid && !locked,
  );
  const set = <K extends keyof Form>(k: K, v: Form[K]) => setForm((f) => ({ ...f, [k]: v }));

  async function regenerate() {
    try {
      const out = await regen.mutateAsync(r.id);
      toast.success(`Regenerated ${out.length} ${out.length === 1 ? "story" : "stories"} for ${r.code}`);
    } catch (e) {
      toast.error(isApiError(e, "QUOTA_EXCEEDED") ? "Daily AI limit reached. Resets at 05:00 PKT." : errorMessage(e));
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5">
          <TypeBadge type={r.type} />
          <PriorityBadge priority={r.priority} />
          <ReviewBadge status={r.review_status} />
          {r.inferred && <Badge tone="info">Inferred</Badge>}
          {r.user_edited && <Badge tone="accent">Edited</Badge>}
          {r.manual && <Badge tone="muted">Added manually</Badge>}
        </div>
        <SaveIndicator state={state} />
      </div>

      <ReviewButtons
        status={r.review_status}
        onChange={(s) => update.mutate({ id: r.id, body: { review_status: s } })}
      />

      {r.ai_suggestion && (
        <div className="rounded-md border border-accent/40 bg-accent-subtle p-3">
          <p className="mb-1 flex items-center gap-1.5 text-small font-medium text-accent">
            <Sparkles className="size-3.5" aria-hidden="true" /> AI suggestion from the last refine
          </p>
          <p className="mb-3 text-small text-fg">{r.ai_suggestion}</p>
          <p className="mb-3 text-caption text-fg-secondary">
            You edited this requirement, so the refine did not change it.
          </p>
          <div className="flex gap-2">
            <Button
              size="sm"
              onClick={() => {
                set("statement", r.ai_suggestion ?? form.statement);
                update.mutate({ id: r.id, body: { dismiss_suggestion: true } });
              }}
            >
              Use as statement
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => update.mutate({ id: r.id, body: { dismiss_suggestion: true } })}
            >
              Dismiss
            </Button>
          </div>
        </div>
      )}

      <div className="flex flex-col gap-4">
        <Field id="r-title" label="Title" error={!form.title.trim() ? "Title is required" : undefined}>
          <Input
            id="r-title"
            value={form.title}
            maxLength={300}
            onChange={(e) => set("title", e.target.value)}
            disabled={locked}
          />
        </Field>
        <Field id="r-statement" label="Statement" error={!form.statement.trim() ? "Statement is required" : undefined}>
          <Textarea
            id="r-statement"
            rows={3}
            className="autosize"
            value={form.statement}
            maxLength={4000}
            onChange={(e) => set("statement", e.target.value)}
            disabled={locked}
          />
        </Field>
        <div className="grid grid-cols-2 gap-3">
          <Field id="r-type" label="Type">
            <Select
              id="r-type"
              value={form.type}
              onChange={(e) => set("type", e.target.value as RequirementType)}
              disabled={locked}
            >
              {(Object.keys(TYPE_LABEL) as RequirementType[]).map((t) => (
                <option key={t} value={t}>
                  {TYPE_LABEL[t]}
                </option>
              ))}
            </Select>
          </Field>
          <Field id="r-priority" label="Priority (MoSCoW)">
            <Select
              id="r-priority"
              value={form.priority}
              onChange={(e) => set("priority", e.target.value as Priority)}
              disabled={locked}
            >
              {(Object.keys(PRIORITY_LABEL) as Priority[]).map((p) => (
                <option key={p} value={p}>
                  {PRIORITY_LABEL[p]}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        {form.type === "non_functional" && (
          <Field id="r-cat" label="Quality category">
            <Select
              id="r-cat"
              value={form.nfr_category ?? ""}
              onChange={(e) => set("nfr_category", (e.target.value || null) as NfrCategory | null)}
              disabled={locked}
            >
              <option value="">Not set</option>
              {NFR_CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c[0].toUpperCase() + c.slice(1)}
                </option>
              ))}
            </Select>
          </Field>
        )}
        {r.priority_reason && (
          <p className="-mt-2 text-caption text-fg-secondary">Why this priority: {r.priority_reason}</p>
        )}
        <Field id="r-rationale" label="Rationale (optional)">
          <Textarea
            id="r-rationale"
            rows={2}
            className="autosize"
            value={form.rationale}
            maxLength={2000}
            onChange={(e) => set("rationale", e.target.value)}
            disabled={locked}
          />
        </Field>
      </div>

      <section aria-labelledby="r-sources" className="flex flex-col gap-2">
        <h3 id="r-sources" className="text-small font-semibold text-fg-secondary uppercase">
          Where it came from
        </h3>
        {r.source_refs.length === 0 || r.inferred ? (
          <p className="flex gap-2 rounded-sm border border-info/40 bg-info/8 p-3 text-small text-fg">
            <Info className="mt-0.5 size-4 shrink-0 text-info" aria-hidden="true" />
            Inferred: no client quote supports this directly. Confirm it with the client or reject it.
          </p>
        ) : null}
        {r.source_refs
          .filter((q) => q.quote)
          .map((q, i) => (
            <figure key={i} className="rounded-sm border border-line bg-surface-2 p-3">
              <blockquote className="border-l-2 border-accent pl-3 text-small text-fg" dir="auto">
                “{q.quote}”
              </blockquote>
              <figcaption className="mt-2 flex items-center gap-2 text-caption text-fg-muted">
                {q.source_title ?? "Source"}
                {!q.verified && <Badge tone="warning">Not found verbatim</Badge>}
              </figcaption>
            </figure>
          ))}
      </section>

      {(form.type === "non_functional" || form.acceptance_criteria.length > 0) && (
        <section aria-labelledby="r-criteria" className="flex flex-col gap-2">
          <h3 id="r-criteria" className="text-small font-semibold text-fg-secondary uppercase">
            Acceptance criteria
          </h3>
          <CriteriaEditor value={form.acceptance_criteria} onChange={(v) => set("acceptance_criteria", v)} />
        </section>
      )}

      {r.type === "functional" && (
        <section aria-labelledby="r-stories" className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <h3 id="r-stories" className="text-small font-semibold text-fg-secondary uppercase">
              User stories ({stories.length})
            </h3>
            <Button size="sm" variant="ghost" onClick={regenerate} loading={regen.isPending} disabled={locked}>
              <RefreshCw /> Regenerate
            </Button>
          </div>
          {stories.length === 0 ? (
            <p className="text-small text-fg-muted">No stories yet.</p>
          ) : (
            <ul className="flex flex-col gap-1.5">
              {stories.map((s) => (
                <li key={s.id}>
                  <button
                    type="button"
                    onClick={() => onOpenStory?.(s.id)}
                    className="w-full rounded-sm border border-line bg-surface-2 p-2.5 text-left text-small hover:border-line-strong"
                  >
                    <span className="mr-2 font-mono text-caption text-fg-muted">{s.code}</span>
                    As a <span className="text-fg">{s.role}</span>, I want {s.goal}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      )}

      <div className="border-t border-line pt-4">
        <Button
          size="sm"
          variant="destructive"
          disabled={locked}
          loading={del.isPending}
          onClick={async () => {
            if (!window.confirm(`Delete ${r.code}? Its stories are deleted too.`)) return;
            try {
              await del.mutateAsync(r.id);
              toast.success(`${r.code} deleted`);
              onDeleted();
            } catch (e) {
              toast.error(errorMessage(e));
            }
          }}
        >
          <Trash2 /> Delete requirement
        </Button>
      </div>
    </div>
  );
}
