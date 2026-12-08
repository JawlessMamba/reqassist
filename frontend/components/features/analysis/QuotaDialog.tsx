"use client";

import { Clock } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogFooter } from "@/components/ui/dialog";
import { formatPkt } from "@/lib/utils";

/** Shown when the daily AI quota is used up (spec §4.3, US-19). */
export function QuotaDialog({
  open,
  onOpenChange,
  resetsAt,
  limit,
}: {
  open: boolean;
  onOpenChange: (o: boolean) => void;
  resetsAt?: string;
  limit?: number;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        title="Daily AI limit reached"
        description={`You have used all ${limit ?? ""} analyses for today. Resets at 05:00 PKT${
          resetsAt ? ` (${formatPkt(resetsAt)})` : ""
        }.`}
      >
        <div className="flex gap-3 rounded-md border border-line bg-surface-2 p-4">
          <Clock className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden="true" />
          <div className="text-small">
            <p className="mb-1.5 font-medium text-fg">What still works</p>
            <ul className="list-disc space-y-1 pl-4 text-fg-secondary">
              <li>Editing, approving and rejecting requirements and stories</li>
              <li>Answering clarifying questions, ready for the next refine</li>
              <li>Adding sources for the next analysis</li>
              <li>Exporting PDF, DOCX, Markdown, Jira CSV and JSON</li>
            </ul>
          </div>
        </div>
        <DialogFooter>
          <Button variant="primary" onClick={() => onOpenChange(false)}>
            Got it
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
