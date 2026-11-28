import { ChevronRight } from "lucide-react";
import type { ReactNode } from "react";

/** Every chart offers its numbers as a table, so no value is reachable only by hovering. */
export function DataTableDisclosure({ children, label = "View data table" }: { children: ReactNode; label?: string }) {
  return (
    <details className="group mt-3 border-t border-border pt-2.5">
      <summary className="flex w-fit cursor-pointer list-none items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRight className="size-3.5 transition-transform group-open:rotate-90" aria-hidden="true" />
        {label}
      </summary>
      <div className="mt-2 max-h-64 overflow-auto rounded-md border border-border">{children}</div>
    </details>
  );
}

export function MiniTable({ headers, rows }: { headers: string[]; rows: ReactNode[][] }) {
  return (
    <table className="w-full text-xs">
      <thead className="sticky top-0 bg-surface-muted">
        <tr>
          {headers.map((h, i) => (
            <th key={h} className={`px-3 py-1.5 font-medium text-muted-foreground ${i === 0 ? "text-left" : "text-right"}`}>
              {h}
            </th>
          ))}
        </tr>
      </thead>
      <tbody className="divide-y divide-border">
        {rows.map((cells, r) => (
          <tr key={r}>
            {cells.map((cell, i) => (
              <td key={i} className={`tabular px-3 py-1.5 ${i === 0 ? "text-left text-muted-foreground" : "text-right"}`}>
                {cell}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}
