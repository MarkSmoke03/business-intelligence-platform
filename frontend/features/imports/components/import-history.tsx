"use client";

import { Trash2 } from "lucide-react";

import { EmptyState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardHeader } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ImportStatusBadge } from "@/features/imports/components/import-status-badge";
import { formatDateTime, formatFileSize, formatInteger, titleCase } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { DataImportSummary } from "@/types/api";

function resultText(item: DataImportSummary): string {
  const c = item.result_counts;
  if (!c) return "—";
  const parts = [
    c.create ? `${formatInteger(c.create)} created` : null,
    c.update ? `${formatInteger(c.update)} updated` : null,
    c.skip_duplicate + c.unchanged ? `${formatInteger(c.skip_duplicate + c.unchanged)} skipped` : null,
  ].filter(Boolean);
  return parts.join(" · ") || "No changes";
}

type Props = {
  imports: DataImportSummary[];
  activeId: string | undefined;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
  busyId: string | null;
  readOnly?: boolean;
};

export function ImportHistory({ imports, activeId, onOpen, onDelete, busyId, readOnly = false }: Props) {
  return (
    <Card>
      <CardHeader title="Import history" description="Every uploaded file, including ones that could not be read" />
      {imports.length === 0 ? (
        <EmptyState title="No imports yet" description="Files you upload will be listed here." />
      ) : (
        <div className="mt-3">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>File</TableHead>
                <TableHead>Uploaded</TableHead>
                <TableHead>Type</TableHead>
                <TableHead className="text-right">Rows</TableHead>
                <TableHead className="text-right">Problems</TableHead>
                <TableHead>Result</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="w-10"><span className="sr-only">Actions</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {imports.map((item) => (
                <TableRow
                  key={item.id}
                  className={cn("cursor-pointer hover:bg-muted/40", item.id === activeId && "bg-muted/60")}
                  onClick={() => onOpen(item.id)}
                >
                  <TableCell className="max-w-64">
                    <button type="button" className="block max-w-full truncate text-left font-medium hover:underline" onClick={() => onOpen(item.id)}>
                      {item.original_filename}
                    </button>
                    <p className="text-xs text-muted-foreground">{formatFileSize(item.file_size_bytes)}</p>
                  </TableCell>
                  <TableCell className="text-muted-foreground">{formatDateTime(item.created_at)}</TableCell>
                  <TableCell className="text-muted-foreground">{item.target_entity ? titleCase(item.target_entity) : "—"}</TableCell>
                  <TableCell className="tabular text-right">{formatInteger(item.total_rows)}</TableCell>
                  <TableCell className="tabular text-right">{item.status === "uploaded" ? "—" : formatInteger(item.error_count)}</TableCell>
                  <TableCell className="text-xs text-muted-foreground">{resultText(item)}</TableCell>
                  <TableCell>
                    <ImportStatusBadge status={item.status} />
                  </TableCell>
                  <TableCell>
                    <Button
                      title={item.status === "completed" ? "Imported files are kept as an audit trail" : undefined}
                      variant="ghost"
                      size="icon-sm"
                      aria-label={`Delete ${item.original_filename}`}
                      disabled={readOnly || busyId === item.id || item.status === "completed"}
                      onClick={(e) => {
                        e.stopPropagation();
                        onDelete(item.id);
                      }}
                    >
                      <Trash2 />
                    </Button>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </Card>
  );
}
