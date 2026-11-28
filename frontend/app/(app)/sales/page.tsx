import type { Metadata } from "next";
import { Suspense } from "react";

import { PanelSkeleton, RevenuePanel } from "@/features/dashboard/components/revenue-panel";
import { TopProductsPanel } from "@/features/dashboard/components/top-products-panel";
import { TransactionsPanel } from "@/features/dashboard/components/transactions-panel";
import { OrdersPanel } from "@/features/dashboard/components/orders-panel";
import { SalesSections } from "@/features/sales/sales-sections";
import { TransactionFilters } from "@/features/sections/components/transaction-filters";
import { parseGranularity, parsePage, parsePeriod } from "@/lib/period";
import { getWorkspace } from "@/lib/workspace";
import type { TransactionStatus } from "@/types/api";

export const metadata: Metadata = { title: "Sales" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;
const STATUSES: TransactionStatus[] = ["paid", "partially_paid", "unpaid", "overdue", "cancelled"];

export default async function SalesPage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  const period = parsePeriod(raw.period, "30d");
  const granularity = parseGranularity(raw.granularity);
  const page = parsePage(raw.page);
  const status = STATUSES.find((s) => s === raw.status);
  const q = typeof raw.q === "string" ? raw.q.slice(0, 100) : undefined;
  const params = { businessId: business.id, period };
  const query: Record<string, string> = { period };
  if (granularity) query.granularity = granularity;
  if (status) query.status = status;
  if (q) query.q = q;

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <Suspense fallback={<PanelSkeleton title="Sales" height="h-24" />}>
        <SalesSections businessId={business.id} period={period} />
      </Suspense>
      <div className="grid gap-6 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <Suspense fallback={<PanelSkeleton title="Revenue" height="h-80" />}>
            <RevenuePanel params={params} granularity={granularity} />
          </Suspense>
        </div>
        <Suspense fallback={<PanelSkeleton title="Order volume" />}>
          <OrdersPanel params={params} granularity={granularity} />
        </Suspense>
      </div>
      <Suspense fallback={<PanelSkeleton title="Product performance" />}>
        <TopProductsPanel params={params} limit={50} title="Product performance" />
      </Suspense>
      <Suspense fallback={<PanelSkeleton title="Transactions" />}>
        <TransactionsPanel
          params={params}
          page={page}
          query={query}
          basePath="/sales"
          filters={{ status, q }}
          pageSize={15}
          toolbar={<TransactionFilters />}
        />
      </Suspense>
    </div>
  );
}
