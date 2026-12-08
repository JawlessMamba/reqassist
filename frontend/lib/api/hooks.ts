"use client";

import { useMutation, useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { apiDownload, apiJson, errorMessage } from "./client";
import type {
  ExportFormat,
  Issue,
  IssueStatus,
  Me,
  Overview,
  OverviewInput,
  Project,
  ProjectCreate,
  ProjectStatus,
  ProjectUpdate,
  Question,
  QuestionUpdate,
  Requirement,
  RequirementCreate,
  RequirementUpdate,
  Run,
  RunMode,
  Source,
  SourceTextCreate,
  SourceUpdate,
  Spec,
  Story,
  StoryCreate,
  StoryUpdate,
} from "./types";

export const keys = {
  me: ["me"] as const,
  projects: (filters: { q?: string; status?: ProjectStatus | "" } = {}) => ["projects", filters] as const,
  project: (id: string) => ["project", id] as const,
  sources: (id: string) => ["sources", id] as const,
  spec: (id: string) => ["spec", id] as const,
  runs: (id: string) => ["runs", id] as const,
  run: (id: string) => ["run", id] as const,
};

// ---------------------------------------------------------------- account
export function useMe() {
  return useQuery({ queryKey: keys.me, queryFn: () => apiJson<Me>("/me") });
}

export function useDeleteAccount() {
  return useMutation({ mutationFn: () => apiJson<void>("/me", { method: "DELETE" }) });
}

// ---------------------------------------------------------------- projects
export function useProjects(filters: { q?: string; status?: ProjectStatus | "" }) {
  return useQuery({
    queryKey: keys.projects(filters),
    queryFn: ({ signal }) =>
      apiJson<Project[]>("/projects", { query: { q: filters.q, status: filters.status }, signal }),
    placeholderData: (prev) => prev,
  });
}

export function useProject(id: string) {
  return useQuery({
    queryKey: keys.project(id),
    queryFn: () => apiJson<Project>(`/projects/${id}`),
    // While an analysis runs the status flips back to ready/draft on its own.
    refetchInterval: (q) => (q.state.data?.status === "analyzing" ? 4000 : false),
  });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ProjectCreate) => apiJson<Project>("/projects", { method: "POST", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });
}

export function useUpdateProject(id: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: ProjectUpdate) => apiJson<Project>(`/projects/${id}`, { method: "PATCH", body }),
    onSuccess: (p) => {
      qc.setQueryData(keys.project(id), p);
      void qc.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiJson<void>(`/projects/${id}`, { method: "DELETE" }),
    onSuccess: (_, id) => {
      qc.removeQueries({ queryKey: keys.project(id) });
      qc.removeQueries({ queryKey: keys.spec(id) });
      void qc.invalidateQueries({ queryKey: ["projects"] });
    },
  });
}

// ---------------------------------------------------------------- sources
const BUSY: Source["status"][] = ["uploaded", "processing"];

export function useSources(projectId: string) {
  return useQuery({
    queryKey: keys.sources(projectId),
    queryFn: () => apiJson<Source[]>(`/projects/${projectId}/sources`),
    refetchInterval: (q) => (q.state.data?.some((s) => BUSY.includes(s.status)) ? 2000 : false),
  });
}

function sourcesChanged(qc: QueryClient, projectId: string) {
  void qc.invalidateQueries({ queryKey: keys.sources(projectId) });
  void qc.invalidateQueries({ queryKey: keys.project(projectId) });
}

export function useAddTextSource(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: SourceTextCreate) =>
      apiJson<Source>(`/projects/${projectId}/sources/text`, { method: "POST", body }),
    onSuccess: () => sourcesChanged(qc, projectId),
  });
}

export function useUploadSource(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => {
      const form = new FormData();
      form.append("file", file);
      return apiJson<Source>(`/projects/${projectId}/sources/upload`, { method: "POST", body: form });
    },
    onSuccess: () => sourcesChanged(qc, projectId),
  });
}

export function useUpdateSource(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: SourceUpdate }) =>
      apiJson<Source>(`/sources/${id}`, { method: "PATCH", body }),
    onMutate: async ({ id, body }) => {
      await qc.cancelQueries({ queryKey: keys.sources(projectId) });
      const prev = qc.getQueryData<Source[]>(keys.sources(projectId));
      qc.setQueryData<Source[]>(keys.sources(projectId), (list) =>
        list?.map((s) => (s.id === id ? { ...s, ...(stripNull(body) as Partial<Source>) } : s)),
      );
      return { prev };
    },
    onError: (e, _v, ctx) => {
      qc.setQueryData(keys.sources(projectId), ctx?.prev);
      toast.error(errorMessage(e));
    },
    onSettled: () => sourcesChanged(qc, projectId),
  });
}

export function useDeleteSource(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiJson<void>(`/sources/${id}`, { method: "DELETE" }),
    onSuccess: () => sourcesChanged(qc, projectId),
  });
}

export function useRetrySource(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiJson<Source>(`/sources/${id}/retry`, { method: "POST" }),
    onSuccess: () => sourcesChanged(qc, projectId),
  });
}

// ---------------------------------------------------------------- analysis
export function useAnalyze(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (mode: RunMode) =>
      apiJson<{ run_id: string }>(`/projects/${projectId}/analyze`, { method: "POST", body: { mode } }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: keys.runs(projectId) });
      void qc.invalidateQueries({ queryKey: keys.me });
    },
  });
}

export function useRuns(projectId: string) {
  return useQuery({
    queryKey: keys.runs(projectId),
    queryFn: () => apiJson<Run[]>(`/projects/${projectId}/runs`),
    refetchInterval: (q) => (q.state.data?.some((r) => r.status === "queued" || r.status === "running") ? 2000 : false),
  });
}

/** Polls a run every 2 s until it finishes (spec Â§2.3). */
export function useRun(runId: string | null) {
  return useQuery({
    queryKey: keys.run(runId ?? "none"),
    queryFn: () => apiJson<Run>(`/runs/${runId}`),
    enabled: Boolean(runId),
    refetchInterval: (q) => (q.state.data && !["queued", "running"].includes(q.state.data.status) ? false : 2000),
  });
}

// ---------------------------------------------------------------- spec
export function useSpec(projectId: string) {
  return useQuery({ queryKey: keys.spec(projectId), queryFn: () => apiJson<Spec>(`/projects/${projectId}/spec`) });
}

function stripNull<T extends object>(o: T): Partial<T> {
  return Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined)) as Partial<T>;
}

/** Optimistic edit of one item inside the cached spec, rolled back with a toast on failure (spec Â§3.1). */
function useSpecItemMutation<TBody extends object, TOut>(
  projectId: string,
  list: "requirements" | "stories" | "issues" | "questions",
  request: (id: string, body: TBody) => Promise<TOut>,
  optimistic: (item: Record<string, unknown>, body: TBody) => Record<string, unknown>,
) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body: TBody }) => request(id, body),
    onMutate: async ({ id, body }) => {
      await qc.cancelQueries({ queryKey: keys.spec(projectId) });
      const prev = qc.getQueryData<Spec>(keys.spec(projectId));
      if (prev) {
        const items = prev[list] as unknown as Record<string, unknown>[];
        qc.setQueryData<Spec>(keys.spec(projectId), {
          ...prev,
          [list]: items.map((it) => (it.id === id ? optimistic(it, body) : it)),
        });
      }
      return { prev };
    },
    onError: (e, _v, ctx) => {
      if (ctx?.prev) qc.setQueryData(keys.spec(projectId), ctx.prev);
      toast.error(`Not saved: ${errorMessage(e)}`);
    },
    onSuccess: (saved) => {
      const prev = qc.getQueryData<Spec>(keys.spec(projectId));
      const item = saved as unknown as { id?: string };
      if (prev && item?.id) {
        const items = prev[list] as unknown as Record<string, unknown>[];
        qc.setQueryData<Spec>(keys.spec(projectId), {
          ...prev,
          [list]: items.map((it) => (it.id === item.id ? (saved as unknown as Record<string, unknown>) : it)),
        });
      }
    },
  });
}

const CONTENT_FIELDS = ["type", "nfr_category", "title", "statement", "rationale", "priority", "acceptance_criteria"];

export function useUpdateRequirement(projectId: string) {
  return useSpecItemMutation<RequirementUpdate, Requirement>(
    projectId,
    "requirements",
    (id, body) => apiJson<Requirement>(`/requirements/${id}`, { method: "PATCH", body: { ...body } }),
    (item, body) => ({
      ...item,
      ...stripNull(body),
      user_edited: item.user_edited || CONTENT_FIELDS.some((f) => f in body),
    }),
  );
}

export function useUpdateStory(projectId: string) {
  return useSpecItemMutation<StoryUpdate, Story>(
    projectId,
    "stories",
    (id, body) => apiJson<Story>(`/stories/${id}`, { method: "PATCH", body: { ...body } }),
    (item, body) => ({ ...item, ...stripNull(body), user_edited: item.user_edited || !("review_status" in body) }),
  );
}

export function useUpdateIssue(projectId: string) {
  return useSpecItemMutation<{ status: IssueStatus }, Issue>(
    projectId,
    "issues",
    (id, body) => apiJson<Issue>(`/issues/${id}`, { method: "PATCH", body }),
    (item, body) => ({ ...item, ...body }),
  );
}

export function useUpdateQuestion(projectId: string) {
  return useSpecItemMutation<QuestionUpdate, Question>(
    projectId,
    "questions",
    (id, body) => apiJson<Question>(`/questions/${id}`, { method: "PATCH", body: { ...body } }),
    (item, body) => ({ ...item, ...stripNull(body) }),
  );
}

export function useSpecRefresh(projectId: string) {
  const qc = useQueryClient();
  return () => {
    void qc.invalidateQueries({ queryKey: keys.spec(projectId) });
    void qc.invalidateQueries({ queryKey: keys.project(projectId) });
  };
}

export function useCreateRequirement(projectId: string) {
  const refresh = useSpecRefresh(projectId);
  return useMutation({
    mutationFn: (body: RequirementCreate) =>
      apiJson<Requirement>(`/projects/${projectId}/requirements`, { method: "POST", body: { ...body } }),
    onSuccess: refresh,
  });
}

export function useDeleteRequirement(projectId: string) {
  const refresh = useSpecRefresh(projectId);
  return useMutation({
    mutationFn: (id: string) => apiJson<void>(`/requirements/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
  });
}

export function useCreateStory(projectId: string) {
  const refresh = useSpecRefresh(projectId);
  return useMutation({
    mutationFn: ({ requirementId, body }: { requirementId: string; body: StoryCreate }) =>
      apiJson<Story>(`/requirements/${requirementId}/stories`, { method: "POST", body: { ...body } }),
    onSuccess: refresh,
  });
}

export function useDeleteStory(projectId: string) {
  const refresh = useSpecRefresh(projectId);
  return useMutation({
    mutationFn: (id: string) => apiJson<void>(`/stories/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
  });
}

export function useRegenerateStories(projectId: string) {
  const qc = useQueryClient();
  const refresh = useSpecRefresh(projectId);
  return useMutation({
    mutationFn: (requirementId: string) =>
      apiJson<Story[]>(`/requirements/${requirementId}/stories/regenerate`, { method: "POST" }),
    onSuccess: () => {
      refresh();
      void qc.invalidateQueries({ queryKey: keys.me });
    },
  });
}

export function useUpdateOverview(projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: OverviewInput) =>
      apiJson<Overview>(`/projects/${projectId}/overview`, { method: "PUT", body: { ...body } }),
    onSuccess: (overview) => {
      qc.setQueryData<Spec>(keys.spec(projectId), (prev) => (prev ? { ...prev, overview } : prev));
    },
    onError: (e) => toast.error(`Not saved: ${errorMessage(e)}`),
  });
}

// ---------------------------------------------------------------- export
export function useExport(projectId: string) {
  return useMutation({
    mutationFn: ({ format, includeRejected }: { format: ExportFormat; includeRejected: boolean }) =>
      apiDownload(`/projects/${projectId}/export`, { query: { format, include_rejected: includeRejected } }),
  });
}
