"use client";

import { useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, Lock, MoreHorizontal, Pencil, Play, RotateCcw, Sparkles, Trash2 } from "lucide-react";
import Link from "next/link";
import { useParams, usePathname, useRouter, useSearchParams } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { AnalysisProgress } from "@/components/features/analysis/AnalysisProgress";
import { QuotaDialog } from "@/components/features/analysis/QuotaDialog";
import { ExportTab } from "@/components/features/export/ExportTab";
import { DeleteProjectDialog, EditProjectDialog } from "@/components/features/projects/ProjectDialogs";
import { StatusBadge } from "@/components/features/projects/StatusBadge";
import { SourcesTab } from "@/components/features/sources/SourcesTab";
import { HistoryTab } from "@/components/features/spec/HistoryTab";
import { IssuesTab } from "@/components/features/spec/IssuesTab";
import { OverviewTab } from "@/components/features/spec/OverviewTab";
import { RequirementDrawer } from "@/components/features/spec/RequirementDrawer";
import { RequirementsTab } from "@/components/features/spec/RequirementsTab";
import { StoriesTab } from "@/components/features/spec/StoriesTab";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorBanner, Skeleton } from "@/components/ui/card";
import {
  Menu,
  MenuContent,
  MenuItem,
  MenuSeparator,
  MenuTrigger,
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
  Tooltip,
} from "@/components/ui/misc";
import { errorMessage, isApiError } from "@/lib/api/client";
import { keys, useAnalyze, useProject, useRun, useRuns, useSources, useSpec } from "@/lib/api/hooks";
import type { RunMode } from "@/lib/api/types";
import { pluralize } from "@/lib/utils";

const TABS = ["sources", "overview", "requirements", "stories", "issues", "history", "export"] as const;
type Tab = (typeof TABS)[number];

export function Workspace() {
  const { id: projectId } = useParams<{ id: string }>();
  const router = useRouter();
  const pathname = usePathname();
  const params = useSearchParams();
  const qc = useQueryClient();

  const tabParam = params.get("tab");
  const tab: Tab = (TABS as readonly string[]).includes(tabParam ?? "") ? (tabParam as Tab) : "sources";
  const setTab = React.useCallback(
    (t: string) => router.replace(`${pathname}?tab=${t}`, { scroll: false }),
    [router, pathname],
  );

  const project = useProject(projectId);
  const spec = useSpec(projectId);
  const sources = useSources(projectId);
  const runs = useRuns(projectId);
  const analyze = useAnalyze(projectId);

  // Track the newest run: the one we just started, else any active run found on load.
  const [startedRunId, setStartedRunId] = React.useState<string | null>(null);
  const activeFromList = runs.data?.find((r) => r.status === "queued" || r.status === "running")?.id ?? null;
  const trackedId = startedRunId ?? activeFromList;
  const run = useRun(trackedId);
  const [dismissed, setDismissed] = React.useState<Set<string>>(() => new Set());

  const [quota, setQuota] = React.useState<{ resetsAt?: string; limit?: number } | null>(null);
  const [editing, setEditing] = React.useState(false);
  const [deleting, setDeleting] = React.useState(false);
  const [selectedReq, setSelectedReq] = React.useState<string | null>(null);
  const [focusStory, setFocusStory] = React.useState<string | null>(null);

  const running = run.data?.status === "queued" || run.data?.status === "running";

  // When a tracked run finishes: refresh everything once, announce it, and open the Overview on success.
  const announced = React.useRef(new Set<string>());
  React.useEffect(() => {
    const r = run.data;
    if (!r || r.status === "queued" || r.status === "running" || announced.current.has(r.id)) return;
    announced.current.add(r.id);
    void qc.invalidateQueries({ queryKey: keys.spec(projectId) });
    void qc.invalidateQueries({ queryKey: keys.project(projectId) });
    void qc.invalidateQueries({ queryKey: keys.runs(projectId) });
    void qc.invalidateQueries({ queryKey: keys.me });
    void qc.invalidateQueries({ queryKey: ["projects"] });
    if (r.status === "succeeded") {
      const c = r.counts ?? {};
      toast.success(
        r.mode === "refine"
          ? `Refine complete: ${c.added ?? 0} added, ${c.updated ?? 0} updated, ${c.resolved_issues ?? 0} issues resolved`
          : `Analysis complete: ${pluralize(c.requirements ?? 0, "requirement")}, ${pluralize(c.stories ?? 0, "story", "stories")}, ${pluralize(c.questions ?? 0, "question")}`,
      );
      setTab(r.mode === "refine" ? "requirements" : "overview");
    }
  }, [run.data, projectId, qc, setTab]);

  async function start(mode: RunMode) {
    try {
      const { run_id } = await analyze.mutateAsync(mode);
      setStartedRunId(run_id);
    } catch (e) {
      if (isApiError(e, "QUOTA_EXCEEDED")) {
        setQuota({ resetsAt: e.details.resets_at as string | undefined, limit: e.details.limit as number | undefined });
      } else if (isApiError(e, "CONFLICT")) {
        toast.error(e.message);
        void runs.refetch();
      } else {
        toast.error(errorMessage(e));
      }
    }
  }

  if (project.isPending) return <WorkspaceSkeleton />;
  if (project.isError) {
    return isApiError(project.error, "NOT_FOUND") ? (
      <EmptyState
        title="Project not found"
        description="It may have been deleted, or it belongs to another workspace."
        action={
          <Link href="/projects" className="text-small font-medium text-accent hover:underline">
            Back to projects
          </Link>
        }
      />
    ) : (
      <ErrorBanner
        message={`Could not load the project. ${errorMessage(project.error)}`}
        onRetry={() => project.refetch()}
      />
    );
  }

  const p = project.data;
  const ready = sources.data?.filter((s) => s.included && s.status === "ready").length ?? 0;
  const hasRun = Boolean(p.current_run_id);
  const s = spec.data;
  const openIssues = s?.issues.filter((i) => i.status === "open").length ?? 0;
  const openQuestions = s?.questions.filter((q) => q.status === "open").length ?? 0;
  const showProgress = run.data && (running || (run.data.status === "failed" && !dismissed.has(run.data.id)));
  const reqByCode = (code: string) => s?.requirements.find((r) => r.code === code)?.id ?? null;

  return (
    <div className="flex flex-col gap-6">
      {/* Header */}
      <div className="flex flex-col gap-4">
        <Link
          href="/projects"
          className="inline-flex w-fit items-center gap-1 text-small text-fg-secondary hover:text-fg"
        >
          <ChevronLeft className="size-4" aria-hidden="true" /> Projects
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <h1 className="truncate text-h2 font-semibold">{p.name}</h1>
              <StatusBadge status={p.status} />
              {p.confidential && (
                <Tooltip content="Confidential: only providers that do not train on data; no Gemini fallback">
                  <Lock className="size-4 text-fg-muted" aria-label="Confidential" />
                </Tooltip>
              )}
            </div>
            <p className="text-small text-fg-secondary">{p.client_name || "No client name"}</p>
          </div>
          <div className="flex items-center gap-2">
            {hasRun ? (
              <>
                <Button
                  variant="secondary"
                  onClick={() => start("initial")}
                  disabled={running || ready === 0}
                  loading={analyze.isPending && analyze.variables === "initial"}
                >
                  <RotateCcw /> Re-analyze
                </Button>
                <Button
                  variant="primary"
                  onClick={() => start("refine")}
                  disabled={running}
                  loading={analyze.isPending && analyze.variables === "refine"}
                >
                  <Sparkles /> Refine
                </Button>
              </>
            ) : (
              <div className="flex flex-col items-end gap-1">
                <Button
                  variant="primary"
                  onClick={() => start("initial")}
                  disabled={running || ready === 0}
                  loading={analyze.isPending}
                >
                  <Play /> Analyze
                </Button>
                {ready === 0 && !running && <span className="text-caption text-fg-muted">Add a source first</span>}
              </div>
            )}
            <Menu>
              <MenuTrigger asChild>
                <Button variant="ghost" size="icon-md" aria-label="Project actions">
                  <MoreHorizontal />
                </Button>
              </MenuTrigger>
              <MenuContent>
                <MenuItem onSelect={() => setEditing(true)}>
                  <Pencil /> Edit project
                </MenuItem>
                <MenuSeparator />
                <MenuItem destructive onSelect={() => setDeleting(true)}>
                  <Trash2 /> Delete project
                </MenuItem>
              </MenuContent>
            </Menu>
          </div>
        </div>
      </div>

      {showProgress && run.data && (
        <AnalysisProgress
          run={run.data}
          retrying={analyze.isPending}
          onRetry={() => start(run.data!.mode)}
          onDismiss={() => setDismissed((d) => new Set(d).add(run.data!.id))}
        />
      )}

      <Tabs value={tab} onValueChange={setTab}>
        <TabsList aria-label="Project sections">
          <TabsTrigger value="sources">Sources{sources.data ? <Count n={sources.data.length} /> : null}</TabsTrigger>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="requirements">Requirements{s ? <Count n={s.requirements.length} /> : null}</TabsTrigger>
          <TabsTrigger value="stories">Stories{s ? <Count n={s.stories.length} /> : null}</TabsTrigger>
          <TabsTrigger value="issues">
            Issues & Questions
            {s ? <Count n={openIssues + openQuestions} accent={openIssues + openQuestions > 0} /> : null}
          </TabsTrigger>
          <TabsTrigger value="history">History</TabsTrigger>
          <TabsTrigger value="export">Export</TabsTrigger>
        </TabsList>

        <div className="pt-6">
          <TabsContent value="sources">
            <SourcesTab projectId={projectId} locked={running} />
          </TabsContent>
          <TabsContent value="history">
            <HistoryTab projectId={projectId} currentRunId={p.current_run_id} />
          </TabsContent>
          {(["overview", "requirements", "stories", "issues", "export"] as const).map((t) => (
            <TabsContent key={t} value={t}>
              {spec.isPending ? (
                <SpecSkeleton />
              ) : spec.isError ? (
                <ErrorBanner
                  message={`Could not load the spec. ${errorMessage(spec.error)}`}
                  onRetry={() => spec.refetch()}
                />
              ) : t === "overview" ? (
                spec.data.overview ? (
                  <OverviewTab projectId={projectId} overview={spec.data.overview} />
                ) : (
                  <EmptyState
                    title="No overview yet"
                    description="Run an analysis to generate the summary, goals, roles, assumptions and glossary."
                    action={
                      <Button onClick={() => setTab("sources")} variant="secondary">
                        Go to sources
                      </Button>
                    }
                  />
                )
              ) : t === "requirements" ? (
                <RequirementsTab
                  projectId={projectId}
                  spec={spec.data}
                  selectedId={selectedReq}
                  onSelect={setSelectedReq}
                  locked={running}
                />
              ) : t === "stories" ? (
                <StoriesTab
                  projectId={projectId}
                  spec={spec.data}
                  focusStoryId={focusStory}
                  onOpenRequirement={setSelectedReq}
                  locked={running}
                />
              ) : t === "issues" ? (
                <IssuesTab
                  projectId={projectId}
                  spec={spec.data}
                  onOpenRequirement={(code) => setSelectedReq(reqByCode(code))}
                  onRefine={() => start("refine")}
                  canRefine={!running && !analyze.isPending}
                />
              ) : (
                <ExportTab projectId={projectId} spec={spec.data} />
              )}
            </TabsContent>
          ))}
        </div>
      </Tabs>

      <RequirementDrawer
        projectId={projectId}
        requirement={s?.requirements.find((r) => r.id === selectedReq) ?? null}
        stories={s?.stories ?? []}
        onClose={() => setSelectedReq(null)}
        onOpenStory={(id) => {
          setSelectedReq(null);
          setFocusStory(id);
          setTab("stories");
        }}
        locked={running}
      />
      <QuotaDialog
        open={quota !== null}
        onOpenChange={(o) => !o && setQuota(null)}
        resetsAt={quota?.resetsAt}
        limit={quota?.limit}
      />
      <EditProjectDialog project={p} open={editing} onOpenChange={setEditing} />
      <DeleteProjectDialog
        project={p}
        open={deleting}
        onOpenChange={setDeleting}
        onDeleted={() => router.replace("/projects")}
      />
    </div>
  );
}

function Count({ n, accent }: { n: number; accent?: boolean }) {
  return (
    <span
      className={
        accent
          ? "rounded-sm bg-accent-subtle px-1.5 font-mono text-caption text-accent"
          : "font-mono text-caption text-fg-muted"
      }
    >
      {n}
    </span>
  );
}

export function WorkspaceSkeleton() {
  return (
    <div className="flex flex-col gap-6" aria-busy="true" aria-label="Loading project">
      <Skeleton className="h-4 w-20" />
      <Skeleton className="h-8 w-72" />
      <Skeleton className="h-10 w-full" />
      <SpecSkeleton />
    </div>
  );
}

function SpecSkeleton() {
  return (
    <div className="flex flex-col gap-2" aria-busy="true">
      {Array.from({ length: 6 }, (_, i) => (
        <Skeleton key={i} className="h-10 w-full" />
      ))}
    </div>
  );
}
