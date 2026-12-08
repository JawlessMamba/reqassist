"use client";

import {
  AlertTriangle,
  AudioLines,
  ChevronDown,
  FileText,
  MessageSquareText,
  Pencil,
  RotateCw,
  Trash2,
  Upload,
} from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorBanner, Skeleton } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/misc";
import { Spinner } from "@/components/ui/spinner";
import { errorMessage } from "@/lib/api/client";
import {
  useAddTextSource,
  useDeleteSource,
  useRetrySource,
  useSources,
  useUpdateSource,
  useUploadSource,
} from "@/lib/api/hooks";
import { LANGUAGE_LABEL, type Source } from "@/lib/api/types";
import { cn, formatBytes, formatNumber, timeAgo } from "@/lib/utils";

const MAX_TEXT = 50_000;
const DOC_EXT = [".pdf", ".docx", ".txt"];
const AUDIO_EXT = [".ogg", ".opus", ".m4a", ".mp3", ".wav", ".webm", ".mp4", ".mpeg", ".mpga", ".flac"];
const MAX_DOC = 10 * 1024 * 1024;
const MAX_AUDIO = 25 * 1024 * 1024;

function ext(name: string): string {
  const i = name.lastIndexOf(".");
  return i >= 0 ? name.slice(i).toLowerCase() : "";
}

/** Client-side pre-check; the backend re-checks type (magic bytes) and size. */
export function checkFile(file: File): string | null {
  const e = ext(file.name);
  if (DOC_EXT.includes(e)) return file.size > MAX_DOC ? `${file.name}: documents can be up to 10 MB.` : null;
  if (AUDIO_EXT.includes(e)) return file.size > MAX_AUDIO ? `${file.name}: voice notes can be up to 25 MB.` : null;
  return `${file.name}: unsupported type. Use PDF, DOCX, TXT or a voice note (OGG, M4A, MP3, WAV).`;
}

export function SourcesTab({ projectId, locked }: { projectId: string; locked: boolean }) {
  const sources = useSources(projectId);
  const [uploading, setUploading] = React.useState<{ id: string; name: string; size: number }[]>([]);
  const upload = useUploadSource(projectId);

  async function uploadFiles(files: File[]) {
    for (const file of files) {
      const problem = checkFile(file);
      if (problem) {
        toast.error(problem);
        continue;
      }
      const id = crypto.randomUUID();
      setUploading((u) => [...u, { id, name: file.name, size: file.size }]);
      try {
        await upload.mutateAsync(file);
      } catch (e) {
        toast.error(`${file.name}: ${errorMessage(e)}`);
      } finally {
        setUploading((u) => u.filter((x) => x.id !== id));
      }
    }
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="grid gap-4 lg:grid-cols-2">
        <Dropzone onFiles={uploadFiles} disabled={locked} />
        <PasteBox projectId={projectId} disabled={locked} />
      </div>

      <section aria-labelledby="sources-heading" className="flex flex-col gap-3">
        <div className="flex items-baseline justify-between">
          <h2 id="sources-heading" className="text-large font-semibold">
            Sources
          </h2>
          {sources.data && sources.data.length > 0 && (
            <p className="text-small text-fg-secondary">
              {sources.data.filter((s) => s.included && s.status === "ready").length} of {sources.data.length} will be
              analyzed
            </p>
          )}
        </div>
        {sources.isPending ? (
          <div className="flex flex-col gap-2">
            {[0, 1].map((i) => (
              <Skeleton key={i} className="h-24 rounded-md" />
            ))}
          </div>
        ) : sources.isError ? (
          <ErrorBanner
            message={`Could not load sources. ${errorMessage(sources.error)}`}
            onRetry={() => sources.refetch()}
          />
        ) : sources.data.length === 0 && uploading.length === 0 ? (
          <p className="rounded-md border border-dashed border-line-strong px-4 py-8 text-center text-small text-fg-secondary">
            No sources yet. Supported: PDF, DOCX, TXT, voice notes, or pasted text (WhatsApp exports are cleaned up
            automatically).
          </p>
        ) : (
          <ul className="stagger flex flex-col gap-2">
            {uploading.map((u) => (
              <li key={u.id} className="flex items-center gap-3 rounded-md border border-line bg-surface-1 p-4">
                <Spinner className="text-accent" />
                <span className="flex-1 truncate text-body">{u.name}</span>
                <span className="text-small text-fg-secondary">Uploading · {formatBytes(u.size)}</span>
              </li>
            ))}
            {sources.data.map((s) => (
              <SourceCard key={s.id} source={s} projectId={projectId} locked={locked} />
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

function Dropzone({ onFiles, disabled }: { onFiles: (f: File[]) => void; disabled: boolean }) {
  const [over, setOver] = React.useState(false);
  const input = React.useRef<HTMLInputElement>(null);
  return (
    <div
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(e) => {
        e.preventDefault();
        setOver(false);
        if (!disabled) onFiles(Array.from(e.dataTransfer.files));
      }}
      className={cn(
        "flex min-h-56 flex-col items-center justify-center gap-3 rounded-md border border-dashed bg-surface-1 p-6 text-center transition-colors duration-150",
        over ? "border-accent bg-accent-subtle" : "border-line-strong",
        disabled && "opacity-60",
      )}
    >
      <Upload className={cn("size-6", over ? "text-accent" : "text-fg-muted")} aria-hidden="true" />
      <div>
        <p className="text-body font-medium">Drop files here</p>
        <p className="text-small text-fg-secondary">PDF, DOCX, TXT up to 10 MB · voice notes up to 25 MB</p>
      </div>
      <Button type="button" size="sm" onClick={() => input.current?.click()} disabled={disabled}>
        Browse files
      </Button>
      <input
        ref={input}
        type="file"
        multiple
        className="sr-only"
        tabIndex={-1}
        aria-label="Upload files"
        accept={[...DOC_EXT, ...AUDIO_EXT, "audio/*"].join(",")}
        onChange={(e) => {
          onFiles(Array.from(e.target.files ?? []));
          e.target.value = "";
        }}
      />
    </div>
  );
}

function PasteBox({ projectId, disabled }: { projectId: string; disabled: boolean }) {
  const [title, setTitle] = React.useState("");
  const [text, setText] = React.useState("");
  const add = useAddTextSource(projectId);
  const over = text.length > MAX_TEXT;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim() || over) return;
    try {
      await add.mutateAsync({ title: title.trim() || defaultTitle(text), text });
      setTitle("");
      setText("");
      toast.success("Text added");
    } catch (err) {
      toast.error(errorMessage(err));
    }
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3 rounded-md border border-line bg-surface-1 p-4">
      <div className="flex items-center gap-2 text-body font-medium">
        <MessageSquareText className="size-4 text-fg-muted" aria-hidden="true" /> Paste text
      </div>
      <Input
        aria-label="Title"
        placeholder="Title, e.g. WhatsApp with client"
        value={title}
        maxLength={300}
        onChange={(e) => setTitle(e.target.value)}
        disabled={disabled}
      />
      <Textarea
        aria-label="Client text"
        aria-invalid={over}
        aria-describedby="paste-count"
        placeholder="Paste a WhatsApp export, email thread or meeting notes…"
        rows={5}
        value={text}
        onChange={(e) => setText(e.target.value)}
        disabled={disabled}
      />
      <div className="flex items-center justify-between gap-3">
        <span id="paste-count" className={cn("font-mono text-caption", over ? "text-danger" : "text-fg-muted")}>
          {formatNumber(text.length)} / {formatNumber(MAX_TEXT)}
          {over && " — over the limit, split it into two sources"}
        </span>
        <Button
          type="submit"
          size="sm"
          variant="primary"
          loading={add.isPending}
          disabled={!text.trim() || over || disabled}
        >
          Add text
        </Button>
      </div>
    </form>
  );
}

function defaultTitle(text: string): string {
  const first = text.trim().split("\n")[0].slice(0, 60);
  return first || "Pasted text";
}

const KIND_ICON = { text: MessageSquareText, document: FileText, audio: AudioLines } as const;
const KIND_LABEL = { text: "Text", document: "Document", audio: "Voice note" } as const;

function SourceCard({ source: s, projectId, locked }: { source: Source; projectId: string; locked: boolean }) {
  const [expanded, setExpanded] = React.useState(false);
  const [editing, setEditing] = React.useState(false);
  const update = useUpdateSource(projectId);
  const remove = useDeleteSource(projectId);
  const retry = useRetrySource(projectId);
  const Icon = KIND_ICON[s.kind];
  const busy = s.status === "uploaded" || s.status === "processing";
  const failed = s.status === "failed";
  const preview = s.raw_text ?? "";

  return (
    <li
      className={cn(
        "rounded-md border bg-surface-1 transition-colors duration-150",
        failed ? "border-danger/50" : "border-line hover:border-line-strong",
        !s.included && !failed && "opacity-70",
      )}
    >
      <div className="flex items-start gap-3 p-4">
        <Icon className={cn("mt-0.5 size-4 shrink-0", failed ? "text-danger" : "text-fg-muted")} aria-hidden="true" />
        <div className="min-w-0 flex-1">
          <p className="truncate text-body font-medium">{s.title}</p>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-fg-secondary">
            <span>{KIND_LABEL[s.kind]}</span>
            {s.size_bytes != null && <span>· {formatBytes(s.size_bytes)}</span>}
            {s.status === "ready" && <span>· {formatNumber(s.word_count)} words</span>}
            {s.audio_seconds != null && <span>· {Math.round(s.audio_seconds)} s audio</span>}
            {s.language && s.status === "ready" && (
              <Badge tone="neutral">{LANGUAGE_LABEL[s.language] ?? s.language}</Badge>
            )}
            <span className="text-fg-muted">· {timeAgo(s.created_at)}</span>
          </div>
        </div>
        {busy ? (
          <span className="flex items-center gap-2 text-small text-fg-secondary" role="status">
            <Spinner className="text-accent" />
            {s.kind === "audio" ? "Transcribing" : "Extracting text"}
          </span>
        ) : failed ? (
          <div className="flex items-center gap-1">
            <Button
              size="sm"
              variant="ghost"
              onClick={() => retry.mutate(s.id)}
              loading={retry.isPending}
              disabled={locked}
            >
              <RotateCw /> Retry
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label={`Remove ${s.title}`}
              onClick={() => remove.mutate(s.id)}
              disabled={locked}
            >
              <Trash2 />
            </Button>
          </div>
        ) : (
          <div className="flex items-center gap-1">
            <label className="mr-2 flex items-center gap-2 text-caption text-fg-secondary">
              Include
              <Switch
                checked={s.included}
                disabled={locked}
                onCheckedChange={(v) => update.mutate({ id: s.id, body: { included: v } })}
                aria-label={`Include ${s.title} in analysis`}
              />
            </label>
            <Button
              size="icon"
              variant="ghost"
              aria-label={`Edit text of ${s.title}`}
              onClick={() => setEditing(true)}
              disabled={locked}
            >
              <Pencil />
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label={`Remove ${s.title}`}
              disabled={locked}
              onClick={() => {
                if (window.confirm(`Remove “${s.title}”? Its text will no longer be analyzed.`)) remove.mutate(s.id);
              }}
            >
              <Trash2 />
            </Button>
          </div>
        )}
      </div>

      {failed && (
        <p className="flex items-start gap-2 border-t border-danger/30 px-4 py-3 text-small text-fg">
          <AlertTriangle className="mt-0.5 size-4 shrink-0 text-danger" aria-hidden="true" />
          {s.error ?? "Processing failed."}
        </p>
      )}

      {s.status === "ready" && preview && (
        <div className="border-t border-line px-4 py-3">
          <p className={cn("text-small whitespace-pre-wrap text-fg-secondary", !expanded && "line-clamp-3")} dir="auto">
            {expanded ? preview : preview.slice(0, 600)}
          </p>
          {preview.length > 240 && (
            <button
              type="button"
              className="mt-1 inline-flex items-center gap-1 text-caption font-medium text-fg-secondary hover:text-fg"
              onClick={() => setExpanded((x) => !x)}
              aria-expanded={expanded}
            >
              {expanded ? "Show less" : "Show all"}
              <ChevronDown className={cn("size-3.5 transition-transform", expanded && "rotate-180")} />
            </button>
          )}
        </div>
      )}

      <EditSourceDialog source={s} open={editing} onOpenChange={setEditing} projectId={projectId} />
    </li>
  );
}

function EditSourceDialog({
  source,
  open,
  onOpenChange,
  projectId,
}: {
  source: Source;
  open: boolean;
  onOpenChange: (o: boolean) => void;
  projectId: string;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title={source.kind === "audio" ? "Edit transcript" : "Edit source text"}
        description="The analysis reads exactly this text. Fix transcription mistakes or remove anything irrelevant."
        className="max-w-2xl"
      >
        {/* Content unmounts when closed, so the form starts from the saved text on every open. */}
        <EditSourceForm source={source} projectId={projectId} onDone={() => onOpenChange(false)} />
      </DialogContent>
    </Dialog>
  );
}

function EditSourceForm({ source, projectId, onDone }: { source: Source; projectId: string; onDone: () => void }) {
  const [title, setTitle] = React.useState(source.title);
  const [text, setText] = React.useState(source.raw_text ?? "");
  const update = useUpdateSource(projectId);
  const over = text.length > MAX_TEXT;

  async function save() {
    try {
      await update.mutateAsync({ id: source.id, body: { title: title.trim() || source.title, raw_text: text } });
      onDone();
      toast.success("Source updated");
    } catch {
      // toast shown by the hook
    }
  }

  return (
    <>
      <Field id="src-title" label="Title">
        <Input id="src-title" value={title} onChange={(e) => setTitle(e.target.value)} maxLength={300} />
      </Field>
      <Field
        id="src-text"
        label="Text"
        error={over ? `Too long: ${formatNumber(text.length)} of ${formatNumber(MAX_TEXT)} characters` : undefined}
      >
        <Textarea
          id="src-text"
          rows={14}
          value={text}
          onChange={(e) => setText(e.target.value)}
          dir="auto"
          aria-invalid={over}
        />
      </Field>
      <DialogFooter>
        <Button variant="ghost" onClick={onDone}>
          Cancel
        </Button>
        <Button variant="primary" onClick={save} loading={update.isPending} disabled={over || !text.trim()}>
          Save
        </Button>
      </DialogFooter>
    </>
  );
}
