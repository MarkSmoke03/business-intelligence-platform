import { ArrowRight, CircleCheck } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { OutcomeCounts, OutcomeTable } from "@/features/imports/components/outcomes";
import { formatDateTime, formatInteger } from "@/lib/format";
import type { DataImportDetail, ProcessingSummary } from "@/types/api";

const WHERE_TO_SEE: Record<ProcessingSummary["target"], { text: string; href?: string; link?: string }> = {
  expenses: { text: "Imported expenses are now included in dashboard figures.", href: "/", link: "View overview" },
  customers: { text: "Customer records are saved. A Customers page is planned for Phase 5." },
  products: { text: "Products are saved to the catalogue. Stock levels are managed separately." },
};

export function ReviewPanel({ detail, summary }: { detail: DataImportDetail; summary: ProcessingSummary }) {
  const written = summary.counts.create + summary.counts.update;
  const next = WHERE_TO_SEE[summary.target];
  return (
    <Card>
      <CardHeader
        title="Review results"
        description={detail.processed_at ? `Imported ${formatDateTime(detail.processed_at)}` : undefined}
      />
      <CardBody className="flex flex-col gap-4">
        <div className="flex items-start gap-3 rounded-md border border-green-200 bg-green-50 px-4 py-3">
          <CircleCheck className="mt-0.5 size-4 shrink-0 text-status-good" aria-hidden="true" />
          <div className="text-sm">
            <p className="font-medium">
              {formatInteger(written)} record{written === 1 ? "" : "s"} written
            </p>
            <p className="mt-0.5 text-xs text-muted-foreground">{next.text}</p>
          </div>
          {next.href ? (
            <Button asChild size="sm" className="ml-auto">
              <Link href={next.href}>
                {next.link}
                <ArrowRight />
              </Link>
            </Button>
          ) : null}
        </div>
        <OutcomeCounts counts={summary.counts} invalidRows={summary.skipped_invalid_rows} tense="past" />
        <OutcomeTable rows={summary.outcomes} tense="past" />
        {summary.outcomes_truncated ? (
          <p className="text-xs text-muted-foreground">Showing the first {summary.outcomes.length} rows.</p>
        ) : null}
        <p className="text-xs text-subtle-foreground">
          This import is kept as the audit trail for the records it created or updated, so it cannot be deleted.
        </p>
      </CardBody>
    </Card>
  );
}
