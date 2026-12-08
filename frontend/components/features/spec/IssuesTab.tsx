"use client";

import { CheckCircle2, Copy, RotateCcw, Sparkles } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Badge, SeverityBadge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { useUpdateIssue, useUpdateQuestion } from "@/lib/api/hooks";
import type { Issue, Question, Severity, Spec } from "@/lib/api/types";
import { cn } from "@/lib/utils";

import { SaveIndicator, useAutosave } from "./shared";

const SEVERITIES: Severity[] = ["high", "medium", "low"];
const RANK: Record<Severity, number> = { high: 0, medium: 1, low: 2 };
const KIND_LABEL: Record<Issue["kind"], string> = {
  ambiguity: "Ambiguity",
  missing_info: "Missing information",
  conflict: "Conflict",
  assumption: "Assumption",
};

/** The open questions as a polite, ready-to-send message for the client (WhatsApp or email). */
export function questionsMessage(projectName: string, questions: Question[]): string {
  const open = questions.filter((q) => q.status === "open").sort((a, b) => RANK[a.priority] - RANK[b.priority]);
  const lines = open.map((q, i) => `${i + 1}. ${q.question}`);
  return [
    `Assalam o alaikum! Thank you for the details about ${projectName}.`,
    `To make sure we build exactly what you need, could you please answer these ${open.length} questions?`,
    "",
    ...lines,
    "",
    "You can reply in English, Urdu or Roman Urdu, or send a voice note. Thank you!",
  ].join("\n");
}

export function IssuesTab({
  projectId,
  spec,
  onOpenRequirement,
  onRefine,
  canRefine,
}: {
  projectId: string;
  spec: Spec;
  onOpenRequirement: (code: string) => void;
  onRefine: () => void;
  canRefine: boolean;
}) {
  const [showClosed, setShowClosed] = React.useState(false);
  const openIssues = spec.issues.filter((i) => i.status === "open");
  const issues = showClosed ? spec.issues : openIssues;
  const questions = [...spec.questions].sort((a, b) => RANK[a.priority] - RANK[b.priority]);
  const answered = spec.questions.filter((q) => q.status === "answered").length;
  const openQuestions = spec.questions.filter((q) => q.status === "open").length;

  async function copyQuestions() {
    try {
      await navigator.clipboard.writeText(questionsMessage(spec.project.name, spec.questions));
      toast.success("Questions copied. Paste them into WhatsApp or email.");
    } catch {
      toast.error("Could not copy. Your browser blocked clipboard access.");
    }
  }

  return (
    <div className="grid gap-8 xl:grid-cols-2">
      <section aria-labelledby="issues-h" className="flex flex-col gap-4">
        <div className="flex items-center justify-between gap-3">
          <h2 id="issues-h" className="text-large font-semibold">
            Issues <span className="text-fg-muted">({openIssues.length} open)</span>
          </h2>
          {spec.issues.length > openIssues.length && (
            <Button size="sm" variant="ghost" onClick={() => setShowClosed((x) => !x)}>
              {showClosed ? "Hide closed" : `Show closed (${spec.issues.length - openIssues.length})`}
            </Button>
          )}
        </div>
        {issues.length === 0 ? (
          <div className="flex flex-col items-center gap-2 rounded-md border border-line bg-surface-1 px-6 py-10 text-center">
            <CheckCircle2 className="size-6 text-success" aria-hidden="true" />
            <p className="text-body font-medium">No issues found</p>
            <p className="text-small text-fg-secondary">Nothing vague, missing or conflicting is open.</p>
          </div>
        ) : (
          SEVERITIES.map((sev) => {
            const list = issues.filter((i) => i.severity === sev);
            if (list.length === 0) return null;
            return (
              <div key={sev} className="flex flex-col gap-2">
                <h3 className="text-caption font-semibold text-fg-secondary uppercase">
                  {sev} · {list.length}
                </h3>
                <ul className="flex flex-col gap-2">
                  {list.map((i) => (
                    <IssueCard key={i.id} projectId={projectId} issue={i} onOpenRequirement={onOpenRequirement} />
                  ))}
                </ul>
              </div>
            );
          })
        )}
      </section>

      <section aria-labelledby="questions-h" className="flex flex-col gap-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 id="questions-h" className="text-large font-semibold">
            Clarifying questions <span className="text-fg-muted">({openQuestions} open)</span>
          </h2>
          <Button size="sm" onClick={copyQuestions} disabled={openQuestions === 0}>
            <Copy /> Copy questions for client
          </Button>
        </div>
        {answered > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-accent/40 bg-accent-subtle px-4 py-3">
            <p className="text-small text-fg">
              {answered} answered. Refine the analysis with these answers; your edits stay untouched.
            </p>
            <Button size="sm" variant="primary" onClick={onRefine} disabled={!canRefine}>
              <Sparkles /> Refine with answers
            </Button>
          </div>
        )}
        {questions.length === 0 ? (
          <p className="rounded-md border border-dashed border-line-strong px-4 py-8 text-center text-small text-fg-secondary">
            No questions yet. They are generated with each analysis.
          </p>
        ) : (
          <ol className="flex flex-col gap-2">
            {questions.map((q, n) => (
              <QuestionCard
                key={q.id}
                projectId={projectId}
                question={q}
                n={n + 1}
                issue={spec.issues.find((i) => i.id === q.issue_id)}
              />
            ))}
          </ol>
        )}
      </section>
    </div>
  );
}

function IssueCard({
  projectId,
  issue: i,
  onOpenRequirement,
}: {
  projectId: string;
  issue: Issue;
  onOpenRequirement: (code: string) => void;
}) {
  const update = useUpdateIssue(projectId);
  const closed = i.status !== "open";
  return (
    <li className={cn("rounded-md border border-line bg-surface-1 p-4", closed && "opacity-60")}>
      <div className="mb-2 flex flex-wrap items-center gap-2">
        <SeverityBadge severity={i.severity} />
        <Badge tone="neutral">{KIND_LABEL[i.kind]}</Badge>
        {i.requirement_codes.map((code) => (
          <button
            key={code}
            type="button"
            onClick={() => onOpenRequirement(code)}
            className="rounded-sm font-mono text-caption text-fg-secondary underline-offset-2 hover:text-accent hover:underline"
          >
            {code}
          </button>
        ))}
        {closed && <Badge tone="muted">{i.status === "resolved" ? "Resolved" : "Dismissed"}</Badge>}
      </div>
      <p className="text-small text-fg">{i.explanation}</p>
      {i.quote && (
        <blockquote className="mt-2 border-l-2 border-line-strong pl-3 text-small text-fg-secondary" dir="auto">
          “{i.quote}”
        </blockquote>
      )}
      {i.suggestion && (
        <p className="mt-2 text-small text-fg-secondary">
          <span className="font-medium text-fg">Suggestion: </span>
          {i.suggestion}
        </p>
      )}
      <div className="mt-3 flex gap-1">
        {closed ? (
          <Button size="sm" variant="ghost" onClick={() => update.mutate({ id: i.id, body: { status: "open" } })}>
            <RotateCcw /> Reopen
          </Button>
        ) : (
          <>
            <Button size="sm" variant="ghost" onClick={() => update.mutate({ id: i.id, body: { status: "resolved" } })}>
              Resolve
            </Button>
            <Button
              size="sm"
              variant="ghost"
              onClick={() => update.mutate({ id: i.id, body: { status: "dismissed" } })}
            >
              Dismiss
            </Button>
          </>
        )}
      </div>
    </li>
  );
}

function QuestionCard({
  projectId,
  question: q,
  n,
  issue,
}: {
  projectId: string;
  question: Question;
  n: number;
  issue?: Issue;
}) {
  const update = useUpdateQuestion(projectId);
  const [answer, setAnswer] = React.useState(q.answer ?? "");
  const { state } = useAutosave(answer, (a) =>
    update.mutateAsync({
      id: q.id,
      body: a.trim() ? { answer: a.trim(), status: "answered" } : { answer: null, status: "open" },
    }),
  );

  return (
    <li
      className={cn(
        "rounded-md border bg-surface-1 p-4",
        q.status === "answered" ? "border-success/40" : "border-line",
      )}
    >
      <div className="mb-1 flex items-start gap-2">
        <span className="pt-0.5 font-mono text-caption text-fg-muted">{n}.</span>
        <p className="flex-1 text-small font-medium text-fg">{q.question}</p>
        {q.status === "answered" ? (
          <CheckCircle2 className="size-4 shrink-0 text-success" aria-label="Answered" />
        ) : (
          <SeverityBadge severity={q.priority} />
        )}
      </div>
      {q.why && <p className="mb-3 pl-5 text-caption text-fg-secondary">Why: {q.why}</p>}
      {issue && <p className="mb-3 pl-5 text-caption text-fg-muted">Linked issue: {issue.explanation}</p>}
      <div className="pl-5">
        <Textarea
          aria-label={`Answer to question ${n}`}
          rows={2}
          className="autosize text-small"
          placeholder={q.status === "skipped" ? "Skipped" : "Client’s answer…"}
          value={answer}
          maxLength={4000}
          onChange={(e) => setAnswer(e.target.value)}
          dir="auto"
        />
        <div className="mt-1.5 flex items-center justify-between">
          <SaveIndicator state={state} />
          {q.status !== "answered" && (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => update.mutate({ id: q.id, body: { status: q.status === "skipped" ? "open" : "skipped" } })}
            >
              {q.status === "skipped" ? "Unskip" : "Skip"}
            </Button>
          )}
        </div>
      </div>
    </li>
  );
}
