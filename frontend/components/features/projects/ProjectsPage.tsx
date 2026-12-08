"use client";

import { Archive, ArchiveRestore, FolderPlus, Lock, MoreHorizontal, Pencil, Plus, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import * as React from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { EmptyState, ErrorBanner, Skeleton } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Menu, MenuContent, MenuItem, MenuSeparator, MenuTrigger, Tooltip } from "@/components/ui/misc";
import { errorMessage } from "@/lib/api/client";
import { useProjects, useUpdateProject } from "@/lib/api/hooks";
import type { Project, ProjectStatus } from "@/lib/api/types";
import { pluralize, timeAgo } from "@/lib/utils";

import { DeleteProjectDialog, EditProjectDialog, NewProjectDialog } from "./ProjectDialogs";
import { StatusBadge } from "./StatusBadge";

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = React.useState(value);
  React.useEffect(() => {
    const t = setTimeout(() => setV(value), ms);
    return () => clearTimeout(t);
  }, [value, ms]);
  return v;
}

export function ProjectsPage() {
  const [q, setQ] = React.useState("");
  const [status, setStatus] = React.useState<ProjectStatus | "">("");
  const [creating, setCreating] = React.useState(false);
  const query = useProjects({ q: useDebounced(q.trim(), 250), status });
  const filtered = Boolean(q.trim() || status);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-h2 font-semibold">Projects</h1>
          <p className="text-small text-fg-secondary">One project per client brief.</p>
        </div>
        <Button variant="primary" onClick={() => setCreating(true)}>
          <Plus /> New project
        </Button>
      </div>

      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search
            className="pointer-events-none absolute top-1/2 left-3 size-4 -translate-y-1/2 text-fg-muted"
            aria-hidden="true"
          />
          <Input
            aria-label="Search projects"
            placeholder="Search by project or client name"
            className="pl-9"
            value={q}
            onChange={(e) => setQ(e.target.value)}
          />
        </div>
        <Select
          aria-label="Filter by status"
          className="sm:w-44"
          value={status}
          onChange={(e) => setStatus(e.target.value as ProjectStatus | "")}
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="analyzing">Analyzing</option>
          <option value="ready">Ready</option>
          <option value="archived">Archived</option>
        </Select>
      </div>

      {query.isPending ? (
        <div className="flex flex-col gap-2" aria-busy="true" aria-label="Loading projects">
          {Array.from({ length: 6 }, (_, i) => (
            <Skeleton key={i} className="h-16 w-full rounded-md" />
          ))}
        </div>
      ) : query.isError ? (
        <ErrorBanner
          message={`Could not load projects. ${errorMessage(query.error)}`}
          onRetry={() => query.refetch()}
        />
      ) : query.data.length === 0 ? (
        filtered ? (
          <EmptyState title="No matching projects" description="Try a different name or status." />
        ) : (
          <EmptyState
            icon={<FolderPlus />}
            title="No projects yet"
            description="Create your first project, then paste a client chat or upload their brief."
            action={
              <Button variant="primary" onClick={() => setCreating(true)}>
                <Plus /> Create your first project
              </Button>
            }
          />
        )
      ) : (
        <ul className="stagger flex flex-col divide-y divide-line overflow-hidden rounded-md border border-line bg-surface-1">
          {query.data.map((p) => (
            <ProjectRow key={p.id} project={p} />
          ))}
        </ul>
      )}

      <NewProjectDialog open={creating} onOpenChange={setCreating} />
    </div>
  );
}

function ProjectRow({ project: p }: { project: Project }) {
  const [editing, setEditing] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);
  const update = useUpdateProject(p.id);

  async function setArchived(archived: boolean) {
    try {
      await update.mutateAsync({ status: archived ? "archived" : p.current_run_id ? "ready" : "draft" });
      toast.success(archived ? "Project archived" : "Project restored");
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <li className="group relative flex items-center gap-4 px-4 py-3 transition-colors duration-150 hover:bg-surface-2">
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <Link
            href={`/projects/${p.id}`}
            className="truncate text-body font-medium text-fg after:absolute after:inset-0 focus-visible:outline-none"
          >
            {p.name}
          </Link>
          {p.confidential && (
            <Tooltip content="Confidential: no Gemini fallback">
              <Lock className="relative size-3.5 shrink-0 text-fg-muted" aria-label="Confidential" />
            </Tooltip>
          )}
        </div>
        <p className="truncate text-small text-fg-secondary">
          {p.client_name || "No client name"} · {pluralize(p.counts.sources, "source")} ·{" "}
          {pluralize(p.counts.requirements, "requirement")}
          {p.counts.open_questions > 0 && ` · ${pluralize(p.counts.open_questions, "open question")}`}
        </p>
      </div>
      <StatusBadge status={p.status} />
      <span className="hidden w-24 text-right text-caption text-fg-muted sm:block">{timeAgo(p.updated_at)}</span>
      <Menu>
        <MenuTrigger asChild>
          <button
            type="button"
            className="relative rounded-sm p-1.5 text-fg-muted hover:bg-surface-3 hover:text-fg"
            aria-label={`Actions for ${p.name}`}
          >
            <MoreHorizontal className="size-4" />
          </button>
        </MenuTrigger>
        <MenuContent>
          <MenuItem onSelect={() => setEditing(true)}>
            <Pencil /> Rename or edit
          </MenuItem>
          {p.status === "archived" ? (
            <MenuItem onSelect={() => setArchived(false)}>
              <ArchiveRestore /> Restore
            </MenuItem>
          ) : (
            <MenuItem onSelect={() => setArchived(true)} disabled={p.status === "analyzing"}>
              <Archive /> Archive
            </MenuItem>
          )}
          <MenuSeparator />
          <MenuItem destructive onSelect={() => setDeleting(true)}>
            <Trash2 /> Delete
          </MenuItem>
        </MenuContent>
      </Menu>
      <EditProjectDialog project={p} open={editing} onOpenChange={setEditing} />
      <DeleteProjectDialog project={p} open={deleting} onOpenChange={setDeleting} />
    </li>
  );
}
