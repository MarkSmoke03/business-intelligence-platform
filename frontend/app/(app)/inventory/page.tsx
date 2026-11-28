import type { Metadata } from "next";
import { Suspense } from "react";

import { PanelSkeleton } from "@/features/dashboard/components/revenue-panel";
import { InventorySections } from "@/features/inventory/inventory-sections";
import { parsePeriod } from "@/lib/period";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Inventory" };

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

export default async function InventoryPage({ searchParams }: { searchParams: SearchParams }) {
  const raw = await searchParams;
  const { business } = await getWorkspace();
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <Suspense fallback={<PanelSkeleton title="Inventory" height="h-96" />}>
        <InventorySections businessId={business.id} period={parsePeriod(raw.period, "30d")} />
      </Suspense>
    </div>
  );
}
