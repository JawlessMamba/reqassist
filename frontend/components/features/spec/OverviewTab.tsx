"use client";

import { Plus, X } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input, Textarea } from "@/components/ui/input";
import { useUpdateOverview } from "@/lib/api/hooks";
import type { Overview, OverviewInput } from "@/lib/api/types";

type Draft = OverviewInput & {
  goals: string[];
  stakeholders: string[];
  assumptions: string[];
  constraints: string[];
  out_of_scope: string[];
  user_roles: { name: string; description: string }[];
  glossary: { term: string; definition: string }[];
  summary: string;
};

function toDraft(o: Overview): Draft {
  return {
    summary: o.summary,
    goals: [...o.goals],
    stakeholders: [...o.stakeholders],
    user_roles: o.user_roles.map((r) => ({ name: r.name, description: r.description })),
    assumptions: [...o.assumptions],
    constraints: [...o.constraints],
    out_of_scope: [...o.out_of_scope],
    glossary: o.glossary.map((g) => ({ term: g.term, definition: g.definition })),
    user_edited: o.user_edited,
  };
}

function clean(d: Draft): Draft {
  const lines = (xs: string[]) => xs.map((x) => x.trim()).filter(Boolean);
  return {
    ...d,
    summary: d.summary.trim(),
    goals: lines(d.goals),
    stakeholders: lines(d.stakeholders),
    assumptions: lines(d.assumptions),
    constraints: lines(d.constraints),
    out_of_scope: lines(d.out_of_scope),
    user_roles: d.user_roles
      .filter((r) => r.name.trim())
      .map((r) => ({ name: r.name.trim(), description: r.description.trim() })),
    glossary: d.glossary
      .filter((g) => g.term.trim())
      .map((g) => ({ term: g.term.trim(), definition: g.definition.trim() })),
  };
}

export function OverviewTab({ projectId, overview }: { projectId: string; overview: Overview }) {
  const [draft, setDraft] = React.useState<Draft>(() => toDraft(overview));
  const save = useUpdateOverview(projectId);
  const original = React.useMemo(() => JSON.stringify(clean(toDraft(overview))), [overview]);
  const dirty = JSON.stringify(clean(draft)) !== original;

  // Pick up server changes (e.g. after a refine) when the user has nothing unsaved.
  const lastOverview = React.useRef(overview);
  React.useEffect(() => {
    if (lastOverview.current !== overview && !dirty) setDraft(toDraft(overview));
    lastOverview.current = overview;
  }, [overview, dirty]);

  const set = <K extends keyof Draft>(k: K, v: Draft[K]) => setDraft((d) => ({ ...d, [k]: v }));

  async function onSave() {
    await save.mutateAsync(clean(draft));
    toast.success("Overview saved");
  }

  return (
    <div className="flex flex-col gap-5 pb-20">
      <Card className="flex flex-col gap-3">
        <div className="flex items-center gap-2">
          <h2 className="text-large font-semibold">Summary</h2>
          {overview.user_edited && <Badge tone="accent">Edited</Badge>}
        </div>
        <Textarea
          aria-label="Project summary"
          rows={5}
          value={draft.summary}
          onChange={(e) => set("summary", e.target.value)}
          placeholder="What the client wants built, for whom, and why."
        />
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <ListCard
          title="Goals"
          items={draft.goals}
          onChange={(v) => set("goals", v)}
          placeholder="Cut aggregator commission"
        />
        <ListCard
          title="Stakeholders"
          items={draft.stakeholders}
          onChange={(v) => set("stakeholders", v)}
          placeholder="Restaurant owner"
        />
      </div>

      <Card className="flex flex-col gap-3">
        <h2 className="text-large font-semibold">User roles</h2>
        <PairList
          items={draft.user_roles.map((r) => [r.name, r.description])}
          labels={["Role", "What they do"]}
          onChange={(rows) =>
            set(
              "user_roles",
              rows.map(([name, description]) => ({ name, description })),
            )
          }
        />
      </Card>

      <div className="grid gap-5 lg:grid-cols-3">
        <ListCard title="Assumptions" items={draft.assumptions} onChange={(v) => set("assumptions", v)} />
        <ListCard title="Constraints" items={draft.constraints} onChange={(v) => set("constraints", v)} />
        <ListCard title="Out of scope" items={draft.out_of_scope} onChange={(v) => set("out_of_scope", v)} />
      </div>

      <Card className="flex flex-col gap-3">
        <h2 className="text-large font-semibold">Glossary</h2>
        <PairList
          items={draft.glossary.map((g) => [g.term, g.definition])}
          labels={["Term", "Definition"]}
          onChange={(rows) =>
            set(
              "glossary",
              rows.map(([term, definition]) => ({ term, definition })),
            )
          }
        />
      </Card>

      {dirty && (
        <div className="fixed right-6 bottom-6 z-30 flex animate-rise items-center gap-3 rounded-md border border-line bg-surface-3 px-4 py-3 shadow-pop">
          <span className="text-small text-fg-secondary">Unsaved changes</span>
          <Button size="sm" variant="ghost" onClick={() => setDraft(toDraft(overview))}>
            Discard
          </Button>
          <Button size="sm" variant="primary" onClick={onSave} loading={save.isPending}>
            Save overview
          </Button>
        </div>
      )}
    </div>
  );
}

function ListCard({
  title,
  items,
  onChange,
  placeholder,
}: {
  title: string;
  items: string[];
  onChange: (v: string[]) => void;
  placeholder?: string;
}) {
  return (
    <Card className="flex flex-col gap-3">
      <h2 className="text-large font-semibold">{title}</h2>
      {items.length === 0 && <p className="text-small text-fg-muted">None yet.</p>}
      <ul className="flex flex-col gap-2">
        {items.map((item, i) => (
          <li key={i} className="flex items-center gap-2">
            <Input
              aria-label={`${title} ${i + 1}`}
              value={item}
              placeholder={placeholder}
              onChange={(e) => onChange(items.map((x, j) => (j === i ? e.target.value : x)))}
              className="h-9"
            />
            <RemoveButton
              label={`Remove ${title.toLowerCase()} ${i + 1}`}
              onClick={() => onChange(items.filter((_, j) => j !== i))}
            />
          </li>
        ))}
      </ul>
      <Button size="sm" variant="ghost" className="self-start" onClick={() => onChange([...items, ""])}>
        <Plus /> Add
      </Button>
    </Card>
  );
}

function PairList({
  items,
  labels,
  onChange,
}: {
  items: [string, string][];
  labels: [string, string];
  onChange: (rows: [string, string][]) => void;
}) {
  return (
    <>
      {items.length === 0 && <p className="text-small text-fg-muted">None yet.</p>}
      <ul className="flex flex-col gap-2">
        {items.map(([a, b], i) => (
          <li
            key={i}
            className="grid grid-cols-[minmax(0,1fr)_auto] items-start gap-2 sm:grid-cols-[200px_minmax(0,1fr)_auto]"
          >
            <Input
              aria-label={`${labels[0]} ${i + 1}`}
              placeholder={labels[0]}
              value={a}
              className="h-9"
              onChange={(e) => onChange(items.map((r, j) => (j === i ? [e.target.value, r[1]] : r)))}
            />
            <Input
              aria-label={`${labels[1]} ${i + 1}`}
              placeholder={labels[1]}
              value={b}
              className="col-span-1 h-9 max-sm:order-3 max-sm:col-span-2"
              onChange={(e) => onChange(items.map((r, j) => (j === i ? [r[0], e.target.value] : r)))}
            />
            <RemoveButton
              label={`Remove ${labels[0].toLowerCase()} ${i + 1}`}
              onClick={() => onChange(items.filter((_, j) => j !== i))}
            />
          </li>
        ))}
      </ul>
      <Button size="sm" variant="ghost" className="self-start" onClick={() => onChange([...items, ["", ""]])}>
        <Plus /> Add
      </Button>
    </>
  );
}

function RemoveButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <button
      type="button"
      aria-label={label}
      onClick={onClick}
      className="shrink-0 rounded-sm p-2 text-fg-muted hover:bg-surface-2 hover:text-fg"
    >
      <X className="size-4" />
    </button>
  );
}
