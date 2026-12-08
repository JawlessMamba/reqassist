import type { Metadata } from "next";

import { Badge, PriorityBadge, SeverityBadge, TypeBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, ErrorBanner, Skeleton } from "@/components/ui/card";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Spinner } from "@/components/ui/spinner";

export const metadata: Metadata = { title: "Design tokens", robots: { index: false } };

const COLORS = [
  ["bg", "bg-bg", "App background"],
  ["surface-1", "bg-surface-1", "Cards, sidebar, panels"],
  ["surface-2", "bg-surface-2", "Inputs, hovered rows"],
  ["surface-3", "bg-surface-3", "Popovers, menus, active row"],
  ["border", "bg-line", "Default borders"],
  ["border-strong", "bg-line-strong", "Hovered borders"],
  ["text-primary", "bg-fg", "Body text, headings"],
  ["text-secondary", "bg-fg-secondary", "Labels, metadata"],
  ["text-muted", "bg-fg-muted", "Placeholders, disabled"],
  ["accent", "bg-accent", "Primary actions, focus"],
  ["accent-hover", "bg-accent-hover", "Hovered primary"],
  ["accent-subtle", "bg-accent-subtle", "Selected rows"],
  ["success", "bg-success", "Approved, completed"],
  ["warning", "bg-warning", "Medium severity"],
  ["danger", "bg-danger", "Errors, destructive"],
  ["info", "bg-info", "Info, Inferred"],
] as const;

const TYPE = [
  ["hero", "text-hero", "48/56"],
  ["h1", "text-h1", "32/40"],
  ["h2", "text-h2", "24/32"],
  ["h3", "text-h3", "20/28"],
  ["large", "text-large", "16/24"],
  ["body", "text-body", "14/22"],
  ["small", "text-small", "13/20"],
  ["caption", "text-caption", "12/16"],
] as const;

/** Token preview (Task 0.2): every color, type size and component variant. */
export default function TokensPage() {
  return (
    <main className="mx-auto flex max-w-content flex-col gap-12 px-8 py-12">
      <h1 className="text-h1 font-semibold">Design tokens</h1>

      <section className="flex flex-col gap-4">
        <h2 className="text-h3 font-semibold">Color</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          {COLORS.map(([name, cls, use]) => (
            <div key={name} className="overflow-hidden rounded-md border border-line">
              <div className={`h-14 ${cls}`} />
              <div className="bg-surface-1 p-2">
                <p className="font-mono text-caption">--{name}</p>
                <p className="text-caption text-fg-muted">{use}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="text-h3 font-semibold">Type</h2>
        {TYPE.map(([name, cls, spec]) => (
          <div key={name} className="flex items-baseline gap-6 border-b border-line pb-3">
            <span className="w-24 shrink-0 font-mono text-caption text-fg-muted">
              {name} {spec}
            </span>
            <span className={`${cls} ${name.startsWith("h") ? "font-semibold" : ""}`}>
              Messy client chats to a clean SRS
            </span>
          </div>
        ))}
        <p className="font-mono text-small">Geist Mono: FR-012 · NFR-003 · 12,030 tokens</p>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="text-h3 font-semibold">Buttons</h2>
        <div className="flex flex-wrap items-center gap-3">
          <Button variant="primary">Primary</Button>
          <Button variant="secondary">Secondary</Button>
          <Button variant="ghost">Ghost</Button>
          <Button variant="destructive">Destructive</Button>
          <Button variant="destructive-solid">Confirm delete</Button>
          <Button variant="primary" loading>
            Loading
          </Button>
          <Button variant="primary" disabled>
            Disabled
          </Button>
          <Button variant="primary" size="sm">
            Small 32px
          </Button>
        </div>
      </section>

      <section className="flex flex-col gap-4">
        <h2 className="text-h3 font-semibold">Badges</h2>
        <div className="flex flex-wrap items-center gap-2">
          <TypeBadge type="functional" />
          <TypeBadge type="non_functional" />
          <TypeBadge type="constraint" />
          <TypeBadge type="business_rule" />
          <PriorityBadge priority="must" />
          <PriorityBadge priority="should" />
          <PriorityBadge priority="could" />
          <PriorityBadge priority="wont" />
          <SeverityBadge severity="high" />
          <SeverityBadge severity="medium" />
          <SeverityBadge severity="low" />
          <Badge tone="info">Inferred</Badge>
          <Badge tone="accent">Edited</Badge>
          <Badge tone="success">Approved</Badge>
        </div>
      </section>

      <section className="grid gap-6 md:grid-cols-2">
        <Card className="flex flex-col gap-4">
          <h2 className="text-h3 font-semibold">Inputs</h2>
          <Field id="t1" label="Default">
            <Input id="t1" placeholder="Placeholder" />
          </Field>
          <Field id="t2" label="Error" error="This field is required">
            <Input id="t2" aria-invalid />
          </Field>
          <Field id="t3" label="Textarea" hint="Hint text">
            <Textarea id="t3" />
          </Field>
        </Card>
        <Card interactive className="flex flex-col gap-4">
          <h2 className="text-h3 font-semibold">States</h2>
          <Skeleton className="h-10" />
          <ErrorBanner message="Could not load projects." />
          <span className="flex items-center gap-2 text-small text-fg-secondary">
            <Spinner className="text-accent" /> Extracting text
          </span>
        </Card>
      </section>
    </main>
  );
}
