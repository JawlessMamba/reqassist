"use client";

import { Braces, FileCode2, FileSpreadsheet, FileText, FileType2 } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/card";
import { Switch } from "@/components/ui/misc";
import { errorMessage } from "@/lib/api/client";
import { useExport } from "@/lib/api/hooks";
import type { ExportFormat, Spec } from "@/lib/api/types";
import { cn } from "@/lib/utils";

const FORMATS: { format: ExportFormat; title: string; body: string; icon: React.ElementType }[] = [
  {
    format: "pdf",
    title: "PDF (SRS)",
    body: "Client-ready SRS with cover page, contents, requirements, stories and open questions.",
    icon: FileText,
  },
  { format: "docx", title: "Word (DOCX)", body: "The same SRS as an editable Word document.", icon: FileType2 },
  { format: "md", title: "Markdown", body: "For a repository wiki, Notion or Confluence.", icon: FileCode2 },
  {
    format: "csv",
    title: "Jira CSV",
    body: "Stories with acceptance criteria for Jira’s CSV importer.",
    icon: FileSpreadsheet,
  },
  { format: "json", title: "JSON", body: "Everything, structured, for other tools.", icon: Braces },
];

export function ExportTab({ projectId, spec }: { projectId: string; spec: Spec }) {
  const [includeRejected, setIncludeRejected] = React.useState(false);
  const [busy, setBusy] = React.useState<ExportFormat | null>(null);
  const exporter = useExport(projectId);
  const rejected = spec.requirements.filter((r) => r.review_status === "rejected").length;

  async function run(format: ExportFormat, title: string) {
    setBusy(format);
    try {
      const filename = await exporter.mutateAsync({ format, includeRejected });
      toast.success(`Downloaded ${filename}`);
    } catch (e) {
      toast.error(`${title} export failed: ${errorMessage(e)}`, {
        action: { label: "Retry", onClick: () => void run(format, title) },
      });
    } finally {
      setBusy(null);
    }
  }

  if (spec.requirements.length === 0) {
    return <EmptyState title="Nothing to export yet" description="Run an analysis or add requirements first." />;
  }

  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center justify-between gap-4 rounded-md border border-line bg-surface-1 px-4 py-3">
        <label htmlFor="inc-rejected" className="text-small">
          Include rejected items <span className="text-fg-muted">({rejected} rejected)</span>
        </label>
        <Switch id="inc-rejected" checked={includeRejected} onCheckedChange={setIncludeRejected} />
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {FORMATS.map((f) => (
          <li
            key={f.format}
            className={cn(
              "flex flex-col gap-3 rounded-md border border-line bg-surface-1 p-5 transition-colors duration-150 hover:border-line-strong",
            )}
          >
            <f.icon className="size-5 text-accent" aria-hidden="true" />
            <div className="flex-1">
              <h3 className="text-body font-semibold">{f.title}</h3>
              <p className="text-small text-fg-secondary">{f.body}</p>
            </div>
            <Button
              size="sm"
              variant={f.format === "pdf" ? "primary" : "secondary"}
              onClick={() => run(f.format, f.title)}
              loading={busy === f.format}
              disabled={busy !== null && busy !== f.format}
              aria-label={busy === f.format ? `Generating ${f.title}…` : `Download ${f.title}`}
            >
              Download
            </Button>
          </li>
        ))}
      </ul>
    </div>
  );
}
