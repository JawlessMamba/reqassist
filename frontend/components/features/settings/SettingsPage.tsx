"use client";

import { useQueryClient } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import * as React from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, ErrorBanner, Skeleton } from "@/components/ui/card";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { Field, Input } from "@/components/ui/input";
import { errorMessage } from "@/lib/api/client";
import { useDeleteAccount, useMe } from "@/lib/api/hooks";
import { supabaseBrowser } from "@/lib/supabase/client";
import { formatNumber, formatPkt } from "@/lib/utils";

export function SettingsPage() {
  const me = useMe();
  const router = useRouter();
  const qc = useQueryClient();
  const [deleting, setDeleting] = React.useState(false);

  async function signOut() {
    await supabaseBrowser().auth.signOut();
    qc.clear();
    router.replace("/login");
    router.refresh();
  }

  return (
    <div className="flex max-w-2xl flex-col gap-6">
      <h1 className="text-h2 font-semibold">Settings</h1>

      {me.isPending ? (
        <div className="flex flex-col gap-4">
          <Skeleton className="h-32 rounded-md" />
          <Skeleton className="h-40 rounded-md" />
        </div>
      ) : me.isError ? (
        <ErrorBanner message={`Could not load your account. ${errorMessage(me.error)}`} onRetry={() => me.refetch()} />
      ) : (
        <>
          <Card className="flex flex-col gap-4">
            <h2 className="text-large font-semibold">Profile</h2>
            <dl className="grid grid-cols-[120px_minmax(0,1fr)] gap-y-2 text-small">
              <dt className="text-fg-secondary">Name</dt>
              <dd>{me.data.user.full_name || "–"}</dd>
              <dt className="text-fg-secondary">Email</dt>
              <dd className="truncate">{me.data.user.email}</dd>
              <dt className="text-fg-secondary">Workspace</dt>
              <dd>
                {me.data.org.name} <span className="text-fg-muted">({me.data.org.role})</span>
              </dd>
            </dl>
          </Card>

          <Card className="flex flex-col gap-4">
            <h2 className="text-large font-semibold">Usage</h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <Stat label="Analyses today" value={`${me.data.usage.analyses} / ${me.data.usage.analyses_limit}`} />
              <Stat label="Analyses this month" value={formatNumber(me.data.usage.month_analyses)} />
              <Stat label="AI tokens this month" value={formatNumber(me.data.usage.month_tokens)} />
            </div>
            <p className="text-caption text-fg-muted">
              The free AI quota resets daily at 05:00 PKT (next reset {formatPkt(me.data.usage.resets_at)}). Editing and
              exporting never use the quota.
            </p>
          </Card>

          <Card className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-large font-semibold">Sign out</h2>
              <p className="text-small text-fg-secondary">Sign out of ReqAssist on this device.</p>
            </div>
            <Button onClick={signOut}>
              <LogOut /> Sign out
            </Button>
          </Card>

          <Card className="flex flex-wrap items-center justify-between gap-4 border-danger/40">
            <div>
              <h2 className="text-large font-semibold">Delete account</h2>
              <p className="text-small text-fg-secondary">
                Permanently deletes your workspace, every project, source file, analysis and your login.
              </p>
            </div>
            <Button variant="destructive" onClick={() => setDeleting(true)}>
              Delete account
            </Button>
          </Card>
          <DeleteAccountDialog open={deleting} onOpenChange={setDeleting} />
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-sm border border-line bg-surface-2 p-3">
      <p className="text-caption text-fg-secondary">{label}</p>
      <p className="font-mono text-h3">{value}</p>
    </div>
  );
}

function DeleteAccountDialog({ open, onOpenChange }: { open: boolean; onOpenChange: (o: boolean) => void }) {
  const [typed, setTyped] = React.useState("");
  const del = useDeleteAccount();
  const router = useRouter();
  const qc = useQueryClient();

  async function confirm() {
    try {
      await del.mutateAsync();
      await supabaseBrowser().auth.signOut();
      qc.clear();
      toast.success("Your account and all its data were deleted.");
      router.replace("/");
      router.refresh();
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
      <DialogContent title="Delete your account?" description="This cannot be undone.">
        <Field id="confirm-delete" label="Type DELETE to confirm">
          <Input id="confirm-delete" value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" />
        </Field>
        <DialogFooter>
          <Button variant="ghost" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive-solid" disabled={typed !== "DELETE"} loading={del.isPending} onClick={confirm}>
            Delete everything
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
