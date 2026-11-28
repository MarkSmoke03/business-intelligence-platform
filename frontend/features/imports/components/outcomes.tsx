import { CircleCheck, CircleMinus, CirclePlus, Copy, PencilLine } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { formatInteger } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { ActionCounts, PlanAction, RowOutcome } from "@/types/api";

const ACTION = {
  create: { tone: "good", icon: CirclePlus, label: "New", future: "Will be created", past: "Created" },
  update: { tone: "info", icon: PencilLine, label: "Update", future: "Will be updated", past: "Updated" },
  unchanged: { tone: "neutral", icon: CircleCheck, label: "Unchanged", future: "Already up to date", past: "Already up to date" },
  skip_duplicate: { tone: "neutral", icon: Copy, label: "Duplicate", future: "Skipped — already exists", past: "Skipped — already existed" },
} as const satisfies Record<PlanAction, unknown>;

export function ActionBadge({ action }: { action: PlanAction }) {
  const config = ACTION[action];
  const Icon = config.icon;
  return (
    <Badge tone={config.tone}>
      <Icon aria-hidden="true" />
      {config.label}
    </Badge>
  );
}

type Tense = "future" | "past";

/** Count tiles: what will happen (confirm) or what happened (review). */
export function OutcomeCounts({
  counts,
  invalidRows,
  tense,
}: {
  counts: ActionCounts;
  invalidRows: number;
  tense: Tense;
}) {
  const tiles: { key: string; label: string; value: number; icon: typeof CirclePlus; emphasis?: boolean }[] = [
    { key: "create", label: ACTION.create[tense], value: counts.create, icon: CirclePlus, emphasis: true },
    { key: "update", label: ACTION.update[tense], value: counts.update, icon: PencilLine, emphasis: true },
    { key: "unchanged", label: "Already up to date", value: counts.unchanged, icon: CircleCheck },
    { key: "skip", label: "Duplicates skipped", value: counts.skip_duplicate, icon: Copy },
    { key: "invalid", label: "Rows with errors skipped", value: invalidRows, icon: CircleMinus },
  ];
  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
      {tiles.map((tile) => {
        const Icon = tile.icon;
        return (
          <div
            key={tile.key}
            className={cn(
              "rounded-md border border-border px-3 py-2.5",
              tile.value === 0 && "opacity-60",
            )}
          >
            <dt className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <Icon className="size-3.5" aria-hidden="true" />
              {tile.label}
            </dt>
            <dd className={cn("mt-1 text-xl font-semibold tracking-tight", !tile.emphasis && "text-muted-foreground")}>
              {formatInteger(tile.value)}
            </dd>
          </div>
        );
      })}
    </dl>
  );
}

export function OutcomeTable({ rows, tense }: { rows: RowOutcome[]; tense: Tense }) {
  return (
    <div className="max-h-96 overflow-auto rounded-md border border-border">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-surface-muted text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-right font-medium">Row</th>
            <th className="px-3 py-2 text-left font-medium">Outcome</th>
            <th className="px-3 py-2 text-left font-medium">Record</th>
            <th className="px-3 py-2 text-left font-medium">Details</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => (
            <tr key={row.row_number}>
              <td className="tabular px-3 py-1.5 text-right text-muted-foreground">{row.row_number}</td>
              <td className="px-3 py-1.5">
                <ActionBadge action={row.action} />
              </td>
              <td className="max-w-96 truncate px-3 py-1.5" title={row.label}>
                {row.label}
              </td>
              <td className="px-3 py-1.5 text-muted-foreground">
                {row.action === "update"
                  ? `${tense === "future" ? "Changes" : "Changed"}: ${row.changes.join(", ")}`
                  : row.action === "create" && row.matches_existing
                    ? "Matches an existing record — imported anyway"
                    : ACTION[row.action][tense]}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
