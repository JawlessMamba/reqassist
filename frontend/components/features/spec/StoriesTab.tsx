"use client";

import { Plus, RefreshCw, Trash2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Badge, PriorityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { errorMessage, isApiError } from "@/lib/api/client";
import { useCreateStory, useDeleteStory, useRegenerateStories, useUpdateStory } from "@/lib/api/hooks";
import {
  PRIORITY_LABEL,
  type Criterion,
  type Priority,
  type Requirement,
  type Spec,
  type Story,
} from "@/lib/api/types";
import { cn } from "@/lib/utils";

import { compareRequirements } from "./RequirementsTab";
import { CriteriaEditor, ReviewBadge, ReviewButtons, SaveIndicator, completeCriteria, useAutosave } from "./shared";

export function StoriesTab({
  projectId,
  spec,
  focusStoryId,
  onOpenRequirement,
  locked,
}: {
  projectId: string;
  spec: Spec;
  focusStoryId: string | null;
  onOpenRequirement: (id: string) => void;
  locked: boolean;
}) {
  const groups = React.useMemo(() => {
    const byReq = new Map<string, Story[]>();
    for (const s of spec.stories) {
      const k = s.requirement_id ?? "none";
      byReq.set(k, [...(byReq.get(k) ?? []), s]);
    }
    const reqs = spec.requirements
      .filter((r) => r.type === "functional" || byReq.has(r.id))
      .sort((a, b) => compareRequirements(a, b, "code"));
    return reqs.map((r) => ({ requirement: r, stories: byReq.get(r.id) ?? [] }));
  }, [spec.requirements, spec.stories]);

  React.useEffect(() => {
    if (focusStoryId)
      document.getElementById(`story-${focusStoryId}`)?.scrollIntoView({ block: "center", behavior: "smooth" });
  }, [focusStoryId]);

  if (spec.stories.length === 0 && groups.length === 0) {
    return (
      <EmptyState
        title="Run an analysis to generate stories"
        description="Every functional requirement gets 1–3 user stories with acceptance criteria."
      />
    );
  }

  const total = spec.stories.length;
  const covered = groups.filter((g) => g.stories.length > 0).length;

  return (
    <div className="flex flex-col gap-6">
      <p className="text-small text-fg-secondary">
        {total} stories · {covered} of {groups.length} functional requirements covered
      </p>
      {groups.map((g) => (
        <RequirementGroup
          key={g.requirement.id}
          projectId={projectId}
          requirement={g.requirement}
          stories={g.stories}
          focusStoryId={focusStoryId}
          onOpenRequirement={onOpenRequirement}
          locked={locked}
        />
      ))}
    </div>
  );
}

function RequirementGroup({
  projectId,
  requirement: r,
  stories,
  focusStoryId,
  onOpenRequirement,
  locked,
}: {
  projectId: string;
  requirement: Requirement;
  stories: Story[];
  focusStoryId: string | null;
  onOpenRequirement: (id: string) => void;
  locked: boolean;
}) {
  const regen = useRegenerateStories(projectId);
  const create = useCreateStory(projectId);

  async function regenerate() {
    if (
      stories.some((s) => s.user_edited) &&
      !window.confirm("Some of these stories were edited. Regenerate anyway? Edited stories are replaced.")
    )
      return;
    try {
      const out = await regen.mutateAsync(r.id);
      toast.success(`Regenerated ${out.length} ${out.length === 1 ? "story" : "stories"} for ${r.code}`);
    } catch (e) {
      toast.error(isApiError(e, "QUOTA_EXCEEDED") ? "Daily AI limit reached. Resets at 05:00 PKT." : errorMessage(e));
    }
  }

  async function addStory() {
    try {
      await create.mutateAsync({
        requirementId: r.id,
        body: { role: "user", goal: "to …", benefit: "…", priority: r.priority, acceptance_criteria: [] },
      });
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <section aria-labelledby={`grp-${r.id}`} className="flex flex-col gap-2">
      <div className="flex flex-wrap items-center gap-2 border-b border-line pb-2">
        <button
          type="button"
          onClick={() => onOpenRequirement(r.id)}
          id={`grp-${r.id}`}
          className="flex min-w-0 flex-1 items-center gap-2 rounded-sm text-left hover:text-accent"
        >
          <span className="font-mono text-caption text-fg-secondary">{r.code}</span>
          <span
            className={cn(
              "truncate text-body font-medium",
              r.review_status === "rejected" && "text-fg-muted line-through",
            )}
          >
            {r.title || r.statement}
          </span>
        </button>
        <Button size="sm" variant="ghost" onClick={regenerate} loading={regen.isPending} disabled={locked}>
          <RefreshCw /> Regenerate
        </Button>
        <Button size="sm" variant="ghost" onClick={addStory} loading={create.isPending} disabled={locked}>
          <Plus /> Story
        </Button>
      </div>
      {stories.length === 0 ? (
        <p className="py-2 text-small text-fg-muted">No stories for this requirement yet.</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {stories.map((s) => (
            <StoryCard key={s.id} projectId={projectId} story={s} focused={s.id === focusStoryId} locked={locked} />
          ))}
        </ul>
      )}
    </section>
  );
}

interface StoryForm {
  role: string;
  goal: string;
  benefit: string;
  priority: Priority;
  acceptance_criteria: Criterion[];
}

function StoryCard({
  projectId,
  story: s,
  focused,
  locked,
}: {
  projectId: string;
  story: Story;
  focused: boolean;
  locked: boolean;
}) {
  const update = useUpdateStory(projectId);
  const del = useDeleteStory(projectId);
  const [form, setForm] = React.useState<StoryForm>({
    role: s.role,
    goal: s.goal,
    benefit: s.benefit,
    priority: s.priority,
    acceptance_criteria: s.acceptance_criteria,
  });
  const valid = Boolean(form.role.trim() && form.goal.trim() && form.benefit.trim());
  const { state } = useAutosave(
    form,
    (f) =>
      update.mutateAsync({
        id: s.id,
        body: {
          role: f.role.trim(),
          goal: f.goal.trim(),
          benefit: f.benefit.trim(),
          priority: f.priority,
          acceptance_criteria: completeCriteria(f.acceptance_criteria),
        },
      }),
    valid && !locked,
  );
  const set = <K extends keyof StoryForm>(k: K, v: StoryForm[K]) => setForm((f) => ({ ...f, [k]: v }));

  return (
    <li
      id={`story-${s.id}`}
      className={cn(
        "rounded-md border bg-surface-1 p-4 transition-colors duration-150",
        focused ? "border-accent" : "border-line hover:border-line-strong",
        s.review_status === "rejected" && "opacity-70",
      )}
    >
      <div className="mb-3 flex flex-wrap items-center gap-2">
        <span className="font-mono text-caption text-fg-secondary">{s.code}</span>
        <PriorityBadge priority={s.priority} />
        <ReviewBadge status={s.review_status} />
        {s.user_edited && <Badge tone="accent">Edited</Badge>}
        <span className="flex-1" />
        <SaveIndicator state={state} />
        <ReviewButtons
          size="icon"
          status={s.review_status}
          onChange={(v) => update.mutate({ id: s.id, body: { review_status: v } })}
        />
        <Button
          size="icon"
          variant="ghost"
          aria-label={`Delete ${s.code}`}
          disabled={locked}
          onClick={() => {
            if (window.confirm(`Delete ${s.code}?`)) del.mutate(s.id, { onError: (e) => toast.error(errorMessage(e)) });
          }}
        >
          <Trash2 />
        </Button>
      </div>

      <div className="grid gap-2 text-small sm:grid-cols-[88px_minmax(0,1fr)] sm:items-center">
        <label htmlFor={`role-${s.id}`} className="text-fg-secondary">
          As a
        </label>
        <Input
          id={`role-${s.id}`}
          className="h-8 text-small"
          value={form.role}
          maxLength={200}
          onChange={(e) => set("role", e.target.value)}
          disabled={locked}
        />
        <label htmlFor={`goal-${s.id}`} className="text-fg-secondary">
          I want
        </label>
        <Input
          id={`goal-${s.id}`}
          className="h-8 text-small"
          value={form.goal}
          maxLength={600}
          onChange={(e) => set("goal", e.target.value)}
          disabled={locked}
        />
        <label htmlFor={`benefit-${s.id}`} className="text-fg-secondary">
          so that
        </label>
        <Input
          id={`benefit-${s.id}`}
          className="h-8 text-small"
          value={form.benefit}
          maxLength={600}
          onChange={(e) => set("benefit", e.target.value)}
          disabled={locked}
        />
        <label htmlFor={`prio-${s.id}`} className="text-fg-secondary">
          Priority
        </label>
        <Select
          id={`prio-${s.id}`}
          className="h-8 w-36 text-small"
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
      </div>
      {!valid && <p className="mt-2 text-caption text-danger">Role, goal and benefit are all required.</p>}

      <div className="mt-4">
        <p className="mb-2 text-caption font-semibold text-fg-secondary uppercase">Acceptance criteria</p>
        <CriteriaEditor value={form.acceptance_criteria} onChange={(v) => set("acceptance_criteria", v)} />
      </div>
      {s.invest_notes && <p className="mt-3 text-caption text-fg-muted">INVEST: {s.invest_notes}</p>}
    </li>
  );
}
