import type { Metadata } from "next";
import { Suspense } from "react";

import { ExpensePanel } from "@/features/dashboard/components/expense-panel";
import { InventoryPanel } from "@/features/dashboard/components/inventory-panel";
import { KpiGrid, KpiGridSkeleton } from "@/features/dashboard/components/kpi-grid";
import { OrdersPanel } from "@/features/dashboard/components/orders-panel";
import { ReceivablesPanel } from "@/features/dashboard/components/receivables-panel";
import { PanelSkeleton, RevenuePanel } from "@/features/dashboard/components/revenue-panel";
import { TopProductsPanel } from "@/features/dashboard/components/top-products-panel";
import { TransactionsPanel } from "@/features/dashboard/components/transactions-panel";
import { parseGranularity, parsePage, parsePeriod } from "@/lib/period";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Overview" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function OverviewPage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  if (!business) return null; // the layout renders the "no workspace" state

  const period = parsePeriod(raw.period);
  const granularity = parseGranularity(raw.granularity);
  const page = parsePage(raw.page);
  const params = { businessId: business.id, period };
  const query: Record<string, string> = { period };
  if (granularity) query.granularity = granularity;

  // Each panel fetches its own data inside a Suspense boundary, so panels stream in
  // independently and one failing endpoint does not blank the whole dashboard.
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <Suspense fallback={<KpiGridSkeleton />}>
        <KpiGrid params={params} />
      </Suspense>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <Suspense fallback={<PanelSkeleton title="Revenue" height="h-80" />}>
            <RevenuePanel params={params} granularity={granularity} />
          </Suspense>
        </div>
        <Suspense fallback={<PanelSkeleton title="Expenses by category" height="h-80" />}>
          <ExpensePanel params={params} />
        </Suspense>
      </div>

      <div className="grid gap-6 xl:grid-cols-3">
        <div className="min-w-0 xl:col-span-2">
          <Suspense fallback={<PanelSkeleton title="Top products" />}>
            <TopProductsPanel params={params} />
          </Suspense>
        </div>
        <Suspense fallback={<PanelSkeleton title="Order volume" />}>
          <OrdersPanel params={params} granularity={granularity} />
        </Suspense>
      </div>

      <div className="grid gap-6 xl:grid-cols-2">
        <Suspense fallback={<PanelSkeleton title="Receivables" />}>
          <ReceivablesPanel params={params} />
        </Suspense>
        <Suspense fallback={<PanelSkeleton title="Inventory health" />}>
          <InventoryPanel params={params} />
        </Suspense>
      </div>

      <Suspense fallback={<PanelSkeleton title="Recent transactions" />}>
        <TransactionsPanel params={params} page={page} query={query} />
      </Suspense>
    </div>
  );
}
