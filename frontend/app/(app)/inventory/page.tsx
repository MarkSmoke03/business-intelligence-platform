import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Inventory" };

export default function InventoryPage() {
  return (
    <PlannedPage
      title="Inventory"
      phase="Phase 5"
      summary="Product-level stock positions, movement history and reorder planning."
      planned={[
        "Stock on hand and value for every SKU",
        "Movement history per product (received vs sold)",
        "Open and overdue purchase orders by supplier",
        "Days of cover and reorder suggestions",
        "Slow-moving and dead stock",
        "Supplier lead-time performance",
      ]}
      availableNow={{ label: "Inventory health", href: "/" }}
    />
  );
}
