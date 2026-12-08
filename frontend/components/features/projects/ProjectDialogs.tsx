"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { Lock } from "lucide-react";
import { useRouter } from "next/navigation";
import * as React from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Field, Input, Textarea } from "@/components/ui/input";
import { Switch } from "@/components/ui/misc";
import { errorMessage } from "@/lib/api/client";
import { useCreateProject, useDeleteProject, useUpdateProject } from "@/lib/api/hooks";
import type { Project } from "@/lib/api/types";

// Mirrors backend ProjectCreate validation.
const projectSchema = z.object({
  name: z.string().trim().min(1, "Give the project a name").max(200),
  client_name: z.string().trim().max(200),
  description: z.string().trim().max(2000),
  confidential: z.boolean(),
});
type ProjectValues = z.infer<typeof projectSchema>;

export function NewProjectDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const router = useRouter();
  const create = useCreateProject();
  const form = useForm<ProjectValues>({
    resolver: zodResolver(projectSchema),
    defaultValues: { name: "", client_name: "", description: "", confidential: true },
  });
  const { errors } = form.formState;

  async function onSubmit(v: ProjectValues) {
    try {
      const p = await create.mutateAsync({
        name: v.name,
        client_name: v.client_name || null,
        description: v.description || null,
        confidential: v.confidential,
      });
      onOpenChange(false);
      form.reset();
      router.push(`/projects/${p.id}?tab=sources`);
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="New project" description="One project per client brief or feature.">
        <form className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
          <Field id="p-name" label="Project name" error={errors.name?.message}>
            <Input
              id="p-name"
              autoFocus
              placeholder="Biryani Point delivery app"
              aria-invalid={Boolean(errors.name)}
              aria-describedby={errors.name ? "p-name-error" : undefined}
              {...form.register("name")}
            />
          </Field>
          <Field id="p-client" label="Client name (optional)" error={errors.client_name?.message}>
            <Input id="p-client" placeholder="Kamran Bhatti" {...form.register("client_name")} />
          </Field>
          <Field id="p-desc" label="Description (optional)" error={errors.description?.message}>
            <Textarea id="p-desc" rows={3} {...form.register("description")} />
          </Field>
          <Controller
            control={form.control}
            name="confidential"
            render={({ field }) => (
              <div className="flex items-start justify-between gap-4 rounded-md border border-line bg-surface-2 p-3">
                <div className="flex gap-3">
                  <Lock className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden="true" />
                  <div>
                    <label htmlFor="p-conf" className="text-small font-medium text-fg">
                      Confidential
                    </label>
                    <p className="text-caption text-fg-secondary">
                      Only use AI providers that do not train on API data. No fallback to Gemini.
                    </p>
                  </div>
                </div>
                <Switch id="p-conf" checked={field.value} onCheckedChange={field.onChange} />
              </div>
            )}
          />
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={create.isPending}>
              Create project
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function EditProjectDialog({
  project,
  open,
  onOpenChange,
}: {
  project: Project;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const update = useUpdateProject(project.id);
  const form = useForm<ProjectValues>({
    resolver: zodResolver(projectSchema),
    values: {
      name: project.name,
      client_name: project.client_name ?? "",
      description: project.description ?? "",
      confidential: project.confidential,
    },
  });
  const { errors } = form.formState;

  async function onSubmit(v: ProjectValues) {
    try {
      await update.mutateAsync({
        name: v.name,
        client_name: v.client_name || null,
        description: v.description || null,
        confidential: v.confidential,
      });
      onOpenChange(false);
      toast.success("Project updated");
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent title="Edit project">
        <form className="flex flex-col gap-4" onSubmit={form.handleSubmit(onSubmit)} noValidate>
          <Field id="e-name" label="Project name" error={errors.name?.message}>
            <Input id="e-name" aria-invalid={Boolean(errors.name)} {...form.register("name")} />
          </Field>
          <Field id="e-client" label="Client name" error={errors.client_name?.message}>
            <Input id="e-client" {...form.register("client_name")} />
          </Field>
          <Field id="e-desc" label="Description" error={errors.description?.message}>
            <Textarea id="e-desc" rows={3} {...form.register("description")} />
          </Field>
          <Controller
            control={form.control}
            name="confidential"
            render={({ field }) => (
              <div className="flex items-center justify-between gap-4 rounded-md border border-line bg-surface-2 p-3">
                <label htmlFor="e-conf" className="text-small font-medium">
                  Confidential (no Gemini fallback)
                </label>
                <Switch id="e-conf" checked={field.value} onCheckedChange={field.onChange} />
              </div>
            )}
          />
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={() => onOpenChange(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" loading={update.isPending}>
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Delete with type-to-confirm (US-03). */
export function DeleteProjectDialog({
  project,
  open,
  onOpenChange,
  onDeleted,
}: {
  project: Pick<Project, "id" | "name">;
  open: boolean;
  onOpenChange: (o: boolean) => void;
  onDeleted?: () => void;
}) {
  const [typed, setTyped] = React.useState("");
  const del = useDeleteProject();
  const matches = typed.trim() === project.name.trim();

  async function confirm() {
    try {
      await del.mutateAsync(project.id);
      onOpenChange(false);
      toast.success(`Deleted “${project.name}”`);
      onDeleted?.();
    } catch (e) {
      toast.error(errorMessage(e));
    }
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(o) => {
        if (!o) setTyped("");
        onOpenChange(o);
      }}
    >
      <DialogContent
        title="Delete project"
        description="This permanently deletes its sources, uploaded files, analysis runs and requirements."
      >
        <Field id="confirm-name" label={`Type “${project.name}” to confirm`}>
          <Input id="confirm-name" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" />
        </Field>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive-solid" disabled={!matches} loading={del.isPending} onClick={confirm}>
            Delete project
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
