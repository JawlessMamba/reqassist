"use client";

import { ArrowDown, ArrowUp, ChevronsUpDown, Plus, Search } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Badge, PriorityBadge, TypeBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Field, Input, Select, Textarea } from "@/components/ui/input";
import { errorMessage } from "@/lib/api/client";
import { useCreateRequirement, useUpdateRequirement } from "@/lib/api/hooks";
import {
  PRIORITY_LABEL,
  TYPE_LABEL,
  type Priority,
  type Requirement,
  type RequirementType,
  type ReviewStatus,
  type Spec,
} from "@/lib/api/types";
import { cn } from "@/lib/utils";

import { ReviewBadge, ReviewButtons } from "./shared";

type SortKey = "code" | "type" | "priority" | "status";
const PRIORITY_ORDER: Record<Priority, number> = { must: 0, should: 1, could: 2, wont: 3 };
const TYPE_ORDER: Record<RequirementType, number> = {
  functional: 0,
  non_functional: 1,
  business_rule: 2,
  constraint: 3,
};
const STATUS_ORDER: Record<ReviewStatus, number> = { draft: 0, approved: 1, rejected: 2 };
const CODE_ORDER: Record<string, number> = { FR: 0, NFR: 1, BR: 2, CON: 3 };

function codeKey(code: string): [number, number] {
  const [prefix, n] = code.split("-");
  return [CODE_ORDER[prefix] ?? 9, Number(n) || 0];
}

export function compareRequirements(a: Requirement, b: Requirement, key: SortKey): number {
  if (key === "type") return TYPE_ORDER[a.type] - TYPE_ORDER[b.type] || compareRequirements(a, b, "code");
  if (key === "priority")
    return PRIORITY_ORDER[a.priority] - PRIORITY_ORDER[b.priority] || compareRequirements(a, b, "code");
  if (key === "status")
    return STATUS_ORDER[a.review_status] - STATUS_ORDER[b.review_status] || compareRequirements(a, b, "code");
  const [pa, na] = codeKey(a.code);
  const [pb, nb] = codeKey(b.code);
  return pa - pb || na - nb;
}

export function RequirementsTab({
  projectId,
  spec,
  selectedId,
  onSelect,
  locked,
}: {
  projectId: string;
  spec: Spec;
  selectedId: string | null;
  onSelect: (id: string) => void;
  locked: boolean;
}) {
  const [q, setQ] = React.useState("");
  const [type, setType] = React.useState<RequirementType | "">("");
  const [priority, setPriority] = React.useState<Priority | "">("");
  const [status, setStatus] = React.useState<ReviewStatus | "">("");
  const [sort, setSort] = React.useState<{ key: SortKey; dir: 1 | -1 }>({ key: "code", dir: 1 });
  const [adding, setAdding] = React.useState(false);
  const update = useUpdateRequirement(projectId);

  const refineRunId = spec.current_run?.mode === "refine" ? spec.current_run.id : null;
  const rows = React.useMemo(() => {
    const needle = q.trim().toLowerCase();
    return spec.requirements
      .filter((r) => !type || r.type === type)
      .filter((r) => !priority || r.priority === priority)
      .filter((r) => !status || r.review_status === status)
      .filter((r) => !needle || `${r.code} ${r.title} ${r.statement}`.toLowerCase().includes(needle))
      .sort((a, b) => compareRequirements(a, b, sort.key) * sort.dir);
  }, [spec.requirements, q, type, priority, status, sort]);

  const counts = {
    total: spec.requirements.length,
    approved: spec.requirements.filter((r) => r.review_status === "approved").length,
    rejected: spec.requirements.filter((r) => r.review_status === "rejected").length,
  };

  if (spec.requirements.length === 0) {
    return (
      <>
        <EmptyState
          title="Run an analysis to generate requirements"
          description="Or add the first one yourself."
          action={
            <Button onClick={() => setAdding(true)} disabled={locked}>
              <Plus /> Add requirement
            </Button>
          }
        />
        <AddRequirementDialog projectId={projectId} open={adding} onOpenChange={setAdding} onCreated={onSelect} />
      </>
    );
  }

  const header = (key: SortKey, label: string, className?: string) => (
    <th
      scope="col"
      className={cn("px-3 font-medium", className)}
      aria-sort={sort.key === key ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
    >
      <button
        type="button"
        className="inline-flex items-center gap-1 rounded-sm hover:text-fg"
        onClick={() => setSort((s) => ({ key, dir: s.key === key ? (s.dir === 1 ? -1 : 1) : 1 }))}
      >
        {label}
        {sort.key === key ? (
          sort.dir === 1 ? (
            <ArrowUp className="size-3" />
          ) : (
            <ArrowDown className="size-3" />
          )
        ) : (
          <ChevronsUpDown className="size-3 opacity-50" />
        )}
      </button>
    </th>
  );

  return (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <div className="relative min-w-48 flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-fg-muted"
            aria-hidden="true"
          />
          <Input
            aria-label="Search requirements"
            placeholder="Search ID or text"
            className="h-9 pl-9"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <Select
          aria-label="Filter by type"
          className="h-9 w-auto"
          value={type}
          onChange={(e) => setType(e.target.value as RequirementType | "")}
        >
          <option value="">All types</option>
          {(Object.keys(TYPE_LABEL) as RequirementType[]).map((t) => (
            <option key={t} value={t}>
              {TYPE_LABEL[t]}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Filter by priority"
          className="h-9 w-auto"
          value={priority}
          onChange={(e) => setPriority(e.target.value as Priority | "")}
        >
          <option value="">All priorities</option>
          {(Object.keys(PRIORITY_LABEL) as Priority[]).map((p) => (
            <option key={p} value={p}>
              {PRIORITY_LABEL[p]}
            </option>
          ))}
        </Select>
        <Select
          aria-label="Filter by review status"
          className="h-9 w-auto"
          value={status}
          onChange={(e) => setStatus(e.target.value as ReviewStatus | "")}
        >
          <option value="">Any status</option>
          <option value="draft">Draft</option>
          <option value="approved">Approved</option>
          <option value="rejected">Rejected</option>
        </Select>
        <Button size="sm" onClick={() => setAdding(true)} disabled={locked}>
          <Plus /> Add
        </Button>
      </div>

      <p className="text-small text-fg-secondary">
        {rows.length === counts.total
          ? `${counts.total} requirements`
          : `${rows.length} of ${counts.total} requirements`}{" "}
        · {counts.approved} approved · {counts.rejected} rejected
      </p>

      {rows.length === 0 ? (
        <EmptyState title="Nothing matches these filters" />
      ) : (
        <>
          {/* Desktop: dense table with sticky header. overflow-clip (not hidden) so the header sticks to the page, not to this box. */}
          <div className="hidden overflow-clip rounded-md border border-line md:block">
            <table className="w-full border-collapse text-small">
              <thead className="sticky top-topbar z-10 bg-surface-1 text-left text-caption text-fg-secondary">
                <tr className="h-9 border-b border-line-strong">
                  {header("code", "ID", "w-24")}
                  <th scope="col" className="px-3 font-medium">
                    Requirement
                  </th>
                  {header("type", "Type", "w-36")}
                  {header("priority", "Priority", "w-24")}
                  {header("status", "Status", "w-28")}
                  <th scope="col" className="w-24 px-3">
                    <span className="sr-only">Review</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => {
                  const selected = r.id === selectedId;
                  const changed = refineRunId !== null && r.run_id === refineRunId;
                  return (
                    <tr
                      key={r.id}
                      onClick={() => onSelect(r.id)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" || e.key === " ") {
                          e.preventDefault();
                          onSelect(r.id);
                        }
                      }}
                      tabIndex={0}
                      aria-selected={selected}
                      className={cn(
                        "h-10 cursor-pointer border-b border-line bg-surface-1 transition-colors duration-150 last:border-b-0 hover:bg-surface-2 focus-visible:bg-surface-2 focus-visible:outline-none",
                        selected && "selected-edge bg-accent-subtle hover:bg-accent-subtle",
                        r.review_status === "rejected" && "text-fg-muted",
                      )}
                    >
                      <td className="px-3 font-mono text-caption text-fg-secondary">{r.code}</td>
                      <td className="max-w-0 px-3 py-2">
                        <div className="flex items-center gap-2">
                          <span className={cn("truncate", r.review_status === "rejected" && "line-through")}>
                            {r.title || r.statement}
                          </span>
                          {r.inferred && <Badge tone="info">Inferred</Badge>}
                          {r.user_edited && <Badge tone="accent">Edited</Badge>}
                          {r.ai_suggestion && <Badge tone="warning">Suggestion</Badge>}
                          {changed && <Badge tone="success">New in v{spec.current_run?.version}</Badge>}
                        </div>
                        {r.title && <p className="truncate text-caption text-fg-muted">{r.statement}</p>}
                      </td>
                      <td className="px-3">
                        <TypeBadge type={r.type} />
                      </td>
                      <td className="px-3">
                        <PriorityBadge priority={r.priority} />
                      </td>
                      <td className="px-3">
                        <ReviewBadge status={r.review_status} />
                      </td>
                      <td className="px-2">
                        <ReviewButtons
                          size="icon"
                          status={r.review_status}
                          onChange={(s) => update.mutate({ id: r.id, body: { review_status: s } })}
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile: cards */}
          <ul className="flex flex-col gap-2 md:hidden">
            {rows.map((r) => (
              <li key={r.id}>
                <button
                  type="button"
                  onClick={() => onSelect(r.id)}
                  className={cn(
                    "flex w-full flex-col gap-2 rounded-md border border-line bg-surface-1 p-3 text-left",
                    r.id === selectedId && "border-accent",
                  )}
                >
                  <div className="flex items-center gap-2">
                    <span className="font-mono text-caption text-fg-secondary">{r.code}</span>
                    <TypeBadge type={r.type} />
                    <PriorityBadge priority={r.priority} />
                    <ReviewBadge status={r.review_status} />
                  </div>
                  <span className="text-small">{r.statement}</span>
                </button>
              </li>
            ))}
          </ul>
        </>
      )}

      <AddRequirementDialog projectId={projectId} open={adding} onOpenChange={setAdding} onCreated={onSelect} />
    </div>
  );
}

function AddRequirementDialog({
  projectId,
  open,
  onOpenChange,
  onCreated,
}: {
  projectId: string;
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onCreated: (id: string) => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Add requirement" description="Added requirements are kept when you re-run the analysis.">
        <AddRequirementForm
          projectId={projectId}
          onDone={(id) => {
            onOpenChange(false);
            if (id) onCreated(id);
          }}
        />
      </DialogContent>
    </Dialog>
  );
}

function AddRequirementForm({ projectId, onDone }: { projectId: string; onDone: (id?: string) => void }) {
  const [title, setTitle] = React.useState("");
  const [statement, setStatement] = React.useState("The system shall ");
  const [type, setType] = React.useState<RequirementType>("functional");
  const [priority, setPriority] = React.useState<Priority>("should");
  const [touched, setTouched] = React.useState(false);
  const create = useCreateRequirement(projectId);
  const valid = title.trim() && statement.trim().length > "The system shall".length;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (!valid) return;
    try {
      const r = await create.mutateAsync({ title: title.trim(), statement: statement.trim(), type, priority });
      toast.success(`${r.code} added`);
      onDone(r.id);
    } catch (err) {
      toast.error(errorMessage(err));
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      <Field id="n-title" label="Title" error={touched && !title.trim() ? "Title is required" : undefined}>
        <Input id="n-title" autoFocus value={title} maxLength={300} onChange={(e) => setTitle(e.target.value)} />
      </Field>
      <Field
        id="n-statement"
        label="Statement"
        error={touched && !valid && title.trim() ? "Write the requirement" : undefined}
      >
        <Textarea
          id="n-statement"
          rows={3}
          value={statement}
          maxLength={4000}
          onChange={(e) => setStatement(e.target.value)}
        />
      </Field>
      <div className="grid grid-cols-2 gap-3">
        <Field id="n-type" label="Type">
          <Select id="n-type" value={type} onChange={(e) => setType(e.target.value as RequirementType)}>
            {(Object.keys(TYPE_LABEL) as RequirementType[]).map((t) => (
              <option key={t} value={t}>
                {TYPE_LABEL[t]}
              </option>
            ))}
          </Select>
        </Field>
        <Field id="n-priority" label="Priority">
          <Select id="n-priority" value={priority} onChange={(e) => setPriority(e.target.value as Priority)}>
            {(Object.keys(PRIORITY_LABEL) as Priority[]).map((p) => (
              <option key={p} value={p}>
                {PRIORITY_LABEL[p]}
              </option>
            ))}
          </Select>
        </Field>
      </div>
      <DialogFooter>
        <Button type="button" variant="ghost" onClick={() => onDone()}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" loading={create.isPending}>
          Add requirement
        </Button>
      </DialogFooter>
    </form>
  );
}
