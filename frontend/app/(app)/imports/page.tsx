import type { Metadata } from "next";

import { ErrorState } from "@/components/feedback";
import { Card } from "@/components/ui/card";
import { ImportWorkspace } from "@/features/imports/components/import-workspace";
import { apiGet } from "@/lib/api/server";
import { settle } from "@/lib/settle";
import { canWrite, getWorkspace } from "@/lib/workspace";
import type { DataImportSummary, ImportTargetSpec } from "@/types/api";

export const metadata: Metadata = { title: "Data Imports" };

export default async function ImportsPage() {
  const { business, user } = await getWorkspace();

  const [targets, history] = await Promise.all([
    settle(apiGet<ImportTargetSpec[]>("/import-targets")),
    settle(apiGet<DataImportSummary[]>(`/businesses/${business.id}/imports`)),
  ]);
  if (!targets.ok || !history.ok) {
    const error = !targets.ok ? targets.error : !history.ok ? history.error : null;
    return (
      <Card className="mx-auto max-w-xl">
        <ErrorState title="Imports could not be loaded" message={error?.message ?? "Unknown error"} />
      </Card>
    );
  }

  return (
    <div className="mx-auto max-w-[1400px]">
      <ImportWorkspace
        businessId={business.id}
        targets={targets.data}
        initialHistory={history.data}
        readOnly={!canWrite(user)}
      />
    </div>
  );
}
