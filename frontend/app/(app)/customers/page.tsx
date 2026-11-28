import type { Metadata } from "next";

import { PlannedPage } from "@/components/planned-page";

export const metadata: Metadata = { title: "Customers" };

export default function CustomersPage() {
  return (
    <PlannedPage
      title="Customers"
      phase="Phase 5"
      summary="Customer profiles with purchase history, payment behaviour and outstanding balances."
      planned={[
        "Customer list with revenue, balance and credit usage",
        "Profile page with order and payment history",
        "Payment behaviour (average days to pay)",
        "Credit-limit utilisation warnings",
        "New vs returning customer revenue",
        "Customer segmentation by type and region",
      ]}
      availableNow={{ label: "Overdue balances", href: "/" }}
    />
  );
}
