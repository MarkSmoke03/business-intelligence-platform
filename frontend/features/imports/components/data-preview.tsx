import { Badge } from "@/components/ui/badge";
import { formatInteger } from "@/lib/format";
import type { ColumnProfile } from "@/types/api";

const TYPE_LABEL: Record<ColumnProfile["inferred_type"], string> = {
  integer: "Whole number",
  decimal: "Number",
  date: "Date",
  text: "Text",
  empty: "Empty",
};

export function ColumnProfiles({ columns, totalRows }: { columns: ColumnProfile[]; totalRows: number }) {
  return (
    <div className="overflow-x-auto rounded-md border border-border">
      <table className="w-full text-xs">
        <thead className="bg-surface-muted text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-left font-medium">Column</th>
            <th className="px-3 py-2 text-left font-medium">Detected type</th>
            <th className="px-3 py-2 text-right font-medium">Empty</th>
            <th className="px-3 py-2 text-right font-medium">Distinct</th>
            <th className="px-3 py-2 text-left font-medium">Sample values</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {columns.map((c) => (
            <tr key={c.name}>
              <td className="px-3 py-2 font-medium whitespace-nowrap">{c.name}</td>
              <td className="px-3 py-2">
                <Badge tone="neutral">{TYPE_LABEL[c.inferred_type]}</Badge>
              </td>
              <td className="tabular px-3 py-2 text-right text-muted-foreground">
                {formatInteger(c.empty_count)}
                <span className="text-subtle-foreground"> / {formatInteger(totalRows)}</span>
              </td>
              <td className="tabular px-3 py-2 text-right text-muted-foreground">{formatInteger(c.unique_count)}</td>
              <td className="max-w-80 truncate px-3 py-2 text-muted-foreground" title={c.sample_values.join(", ")}>
                {c.sample_values.join(" · ") || "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PreviewRows({ columns, rows }: { columns: string[]; rows: Record<string, string>[] }) {
  return (
    <div className="max-h-80 overflow-auto rounded-md border border-border">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-surface-muted text-muted-foreground">
          <tr>
            <th className="px-3 py-2 text-right font-medium">Row</th>
            {columns.map((c) => (
              <th key={c} className="px-3 py-2 text-left font-medium whitespace-nowrap">{c}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row, i) => (
            <tr key={i}>
              {/* Spreadsheet row numbers assume no blank lines before this row. */}
              <td className="tabular px-3 py-1.5 text-right text-subtle-foreground">{i + 2}</td>
              {columns.map((c) => (
                <td key={c} className="max-w-64 truncate px-3 py-1.5 whitespace-nowrap" title={row[c]}>
                  {row[c] === "" ? <span className="text-subtle-foreground">—</span> : row[c]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
