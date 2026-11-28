import type { Metadata } from "next";
import { Suspense } from "react";

import { PanelSkeleton } from "@/features/dashboard/components/revenue-panel";
import { ReceivablesPanel } from "@/features/dashboard/components/receivables-panel";
import { FinanceSections } from "@/features/finance/finance-sections";
import { parsePeriod } from "@/lib/period";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Finance" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function FinancePage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  const period = parsePeriod(raw.period, "12m");

  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <Suspense fallback={<PanelSkeleton title="Finance" height="h-96" />}>
        <FinanceSections businessId={business.id} period={period} />
      </Suspense>
      <Suspense fallback={<PanelSkeleton title="Receivables" />}>
        <ReceivablesPanel params={{ businessId: business.id, period }} />
      </Suspense>
    </div>
  );
}
