import { Badge, type BadgeProps } from "@/components/ui/badge";
import type { ProjectStatus } from "@/lib/api/types";

const TONE: Record<ProjectStatus, BadgeProps["tone"]> = {
  draft: "neutral",
  analyzing: "accent",
  ready: "success",
  archived: "muted",
};

const LABEL: Record<ProjectStatus, string> = {
  draft: "Draft",
  analyzing: "Analyzing",
  ready: "Ready",
  archived: "Archived",
};

export function StatusBadge({ status }: { status: ProjectStatus }) {
  return <Badge tone={TONE[status]}>{LABEL[status]}</Badge>;
}
