import { cva, type VariantProps } from "class-variance-authority";
import * as React from "react";

import type { Priority, RequirementType, Severity } from "@/lib/api/types";
import { PRIORITY_LABEL, TYPE_LABEL } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex h-5 shrink-0 items-center gap-1 rounded-sm px-1.5 text-caption font-medium whitespace-nowrap",
  {
    variants: {
      tone: {
        neutral: "border border-line-strong text-fg-secondary",
        muted: "bg-surface-3 text-fg-muted",
        accent: "bg-accent-subtle text-accent",
        info: "border border-info/50 text-info",
        success: "bg-success/12 text-success",
        warning: "bg-warning/12 text-warning",
        danger: "bg-danger/12 text-danger",
        strike: "bg-surface-3 text-fg-muted line-through",
      },
    },
    defaultVariants: { tone: "neutral" },
  },
);

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement>, VariantProps<typeof badgeVariants> {}

export function Badge({ className, tone, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ tone }), className)} {...props} />;
}

// Spec §4.1: Functional = grey outline; Non-functional = info outline; Constraint = muted solid.
const TYPE_TONE: Record<RequirementType, BadgeProps["tone"]> = {
  functional: "neutral",
  non_functional: "info",
  constraint: "muted",
  business_rule: "muted",
};

export function TypeBadge({ type }: { type: RequirementType }) {
  return <Badge tone={TYPE_TONE[type]}>{TYPE_LABEL[type]}</Badge>;
}

// Must = accent subtle; Should = grey; Could = muted; Won't = struck-through muted.
const PRIORITY_TONE: Record<Priority, BadgeProps["tone"]> = {
  must: "accent",
  should: "neutral",
  could: "muted",
  wont: "strike",
};

export function PriorityBadge({ priority }: { priority: Priority }) {
  return <Badge tone={PRIORITY_TONE[priority]}>{PRIORITY_LABEL[priority]}</Badge>;
}

const SEVERITY_TONE: Record<Severity, BadgeProps["tone"]> = { high: "danger", medium: "warning", low: "neutral" };

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <Badge tone={SEVERITY_TONE[severity]}>{severity[0].toUpperCase() + severity.slice(1)}</Badge>;
}
