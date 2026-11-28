import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Sales" };

export default function SalesPage() {
  return (
    <PlannedPage
      title="Sales analysis"
      phase="Phase 5"
      summary="A dedicated view of revenue and order performance, with filtering by customer, product and region."
      planned={[
        "Revenue by product, category and customer type",
        "Sales by region and delivery route",
        "Searchable, filterable transaction list",
        "Delivery performance (on-time vs delayed)",
        "Price and margin trends per product",
        "Export of filtered results",
      ]}
      availableNow={{ label: "Revenue & top products", href: "/" }}
    />
  );
}
