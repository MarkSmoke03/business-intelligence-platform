import { CalendarRange, Download, FileSpreadsheet, Timer } from "lucide-react";
import type { Metadata } from "next";

import { ErrorState } from "@/components/feedback";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { apiGet } from "@/lib/api/server";
import { PERIOD_PRESETS, parsePeriod } from "@/lib/period";
import { settle } from "@/lib/settle";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Reports" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;
type ReportInfo = { key: string; title: string; description: string; uses_period: boolean };

export default async function ReportsPage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  const period = parsePeriod(raw.period, "30d");
  const periodLabel = PERIOD_PRESETS.find((p) => p.value === period)?.label ?? period;
  const reports = await settle(apiGet<ReportInfo[]>("/reports"));

  if (!reports.ok) {
    return (
      <Card className="mx-auto max-w-xl">
        <ErrorState title="Reports could not be loaded" message={reports.error.message} />
      </Card>
    );
  }

  return (
    <div className="mx-auto flex max-w-[1100px] flex-col gap-4">
      <p className="text-sm text-muted-foreground">
        Each report is a CSV file that opens in Excel or Google Sheets. Figures come from the same calculations as the
        dashboards, so they always match what you see on screen.
      </p>
      <div className="grid gap-4 md:grid-cols-2">
        {reports.data.map((report) => {
          // Same-origin link through the /api/backend proxy: the session cookie authorises it.
          const href = `/api/backend/v1/businesses/${business.id}/reports/${report.key}.csv${
            report.uses_period ? `?period=${period}` : ""
          }`;
          return (
            <Card key={report.key} className="flex flex-col p-5">
              <div className="flex items-start gap-3">
                <div className="flex size-9 shrink-0 items-center justify-center rounded-md border border-border bg-surface-muted">
                  <FileSpreadsheet className="size-4 text-muted-foreground" aria-hidden="true" />
                </div>
                <div className="min-w-0">
                  <h2 className="text-sm font-semibold">{report.title}</h2>
                  <p className="mt-0.5 text-xs text-muted-foreground">{report.description}</p>
                </div>
              </div>
              <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
                {report.uses_period ? (
                  <Badge>
                    <CalendarRange aria-hidden="true" />
                    {periodLabel}
                  </Badge>
                ) : (
                  <Badge>
                    <Timer aria-hidden="true" />
                    As of today
                  </Badge>
                )}
                <a
                  href={href}
                  download
                  className="inline-flex h-8 items-center gap-2 rounded-md border border-border bg-surface px-3 text-sm font-medium shadow-card hover:bg-muted"
                >
                  <Download className="size-4" aria-hidden="true" />
                  Download CSV
                </a>
              </div>
            </Card>
          );
        })}
      </div>
      <p className="text-xs text-subtle-foreground">
        Change the period with the selector at the top of the page. Text that a spreadsheet could run as a formula is
        neutralised in every export.
      </p>
    </div>
  );
}
