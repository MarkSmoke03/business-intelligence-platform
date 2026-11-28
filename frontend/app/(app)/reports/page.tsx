import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Reports" };

export default function ReportsPage() {
  return (
    <PlannedPage
      title="Reports"
      phase="Phase 6"
      summary="Standard business reports generated from the same calculations as the dashboard, exportable for sharing."
      planned={[
        "Monthly management summary",
        "Aged receivables report",
        "Stock valuation report",
        "Expense report by category",
        "CSV and PDF export",
        "Plain-language insight summaries (AI phase)",
      ]}
    />
  );
}
