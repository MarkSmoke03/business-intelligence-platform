import { CircleAlert, CircleCheck } from "lucide-react";

import { formatInteger } from "@/lib/format";
import type { DataImportDetail } from "@/types/api";

export function ValidationResults({ detail }: { detail: DataImportDetail }) {
  const passed = detail.status === "validated";
  return (
    <div className="flex flex-col gap-4">
      <div className={`flex items-start gap-3 rounded-md border px-4 py-3 ${passed ? "border-green-200 bg-green-50" : "border-amber-200 bg-amber-50"}`}>
        {passed ? (
          <CircleCheck className="mt-0.5 size-4 shrink-0 text-status-good" aria-hidden="true" />
        ) : (
          <CircleAlert className="mt-0.5 size-4 shrink-0 text-status-serious" aria-hidden="true" />
        )}
        <div className="text-sm">
          <p className="font-medium">
            {passed ? "All rows passed validation" : `${formatInteger(detail.error_count)} problem${detail.error_count === 1 ? "" : "s"} found`}
          </p>
          <p className="mt-0.5 text-xs text-muted-foreground">
            {formatInteger(detail.valid_rows ?? 0)} of {formatInteger(detail.total_rows)} rows are valid
            {detail.invalid_rows ? ` · ${formatInteger(detail.invalid_rows)} rows need fixing` : ""}.
            {detail.status === "completed" ? "" : " Nothing has been written to your business data."}
          </p>
        </div>
      </div>

      {detail.errors.length > 0 ? (
        <div className="max-h-96 overflow-auto rounded-md border border-border">
          <table className="w-full text-xs">
            <thead className="sticky top-0 bg-surface-muted text-muted-foreground">
              <tr>
                <th className="px-3 py-2 text-right font-medium">Row</th>
                <th className="px-3 py-2 text-left font-medium">Column</th>
                <th className="px-3 py-2 text-left font-medium">Value</th>
                <th className="px-3 py-2 text-left font-medium">Problem</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {detail.errors.map((e, i) => (
                <tr key={`${e.row_number}-${e.column_name}-${i}`}>
                  <td className="tabular px-3 py-1.5 text-right text-muted-foreground">{e.row_number ?? "File"}</td>
                  <td className="px-3 py-1.5 whitespace-nowrap">{e.column_name ?? "—"}</td>
                  <td className="max-w-40 truncate px-3 py-1.5 font-mono text-muted-foreground" title={e.raw_value ?? ""}>
                    {e.raw_value ?? "(empty)"}
                  </td>
                  <td className="px-3 py-1.5">{e.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}
      {detail.errors_truncated ? (
        <p className="text-xs text-muted-foreground">Showing the first {detail.errors.length} problems.</p>
      ) : null}
    </div>
  );
}
