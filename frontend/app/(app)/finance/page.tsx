import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Finance" };

export default function FinancePage() {
  return (
    <PlannedPage
      title="Finance"
      phase="Phase 5"
      summary="Profitability, receivables and payables in one place, with cash-flow tracking based on actual payment dates."
      planned={[
        "Profit and loss by month",
        "Receivables by customer with invoice drill-down",
        "Supplier payables and purchase-order commitments",
        "Cash in vs cash out (payments received and made)",
        "Expense trends by category and supplier",
        "Days sales outstanding (DSO) over time",
      ]}
      availableNow={{ label: "Expenses & receivables", href: "/" }}
    />
  );
}
