"use client";

import { FileSpreadsheet, UploadCloud } from "lucide-react";
import { useId, useRef, useState, type DragEvent } from "react";

import { Button } from "@/components/ui/button";
import { formatFileSize } from "@/lib/format";
import { cn } from "@/lib/utils";

type Props = {
  file: File | null;
  onSelect: (file: File) => void;
  onClear: () => void;
  onUpload: () => void;
  uploading: boolean;
  problem: string | null;
};

export function Dropzone({ file, onSelect, onClear, onUpload, uploading, problem }: Props) {
  const inputId = useId();
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function handleDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    const dropped = event.dataTransfer.files[0];
    if (dropped) onSelect(dropped);
  }

  if (file) {
    return (
      <div className="rounded-lg border border-border bg-surface-muted p-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="flex size-10 items-center justify-center rounded-md border border-border bg-surface">
            <FileSpreadsheet className="size-5 text-muted-foreground" aria-hidden="true" />
          </div>
          <dl className="grid min-w-0 flex-1 grid-cols-2 gap-x-6 gap-y-1 text-xs sm:grid-cols-4">
            <div className="col-span-2 min-w-0 sm:col-span-1">
              <dt className="text-muted-foreground">File</dt>
              <dd className="truncate font-medium text-foreground" title={file.name}>{file.name}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Size</dt>
              <dd className="font-medium">{formatFileSize(file.size)}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Type</dt>
              <dd className="font-medium">{file.name.toLowerCase().endsWith(".xlsx") ? "Excel workbook" : "CSV"}</dd>
            </div>
            <div>
              <dt className="text-muted-foreground">Last modified</dt>
              <dd className="font-medium">{new Date(file.lastModified).toLocaleDateString("en-GB")}</dd>
            </div>
          </dl>
          <div className="flex gap-2">
            <Button variant="ghost" size="sm" onClick={onClear} disabled={uploading}>
              Choose another
            </Button>
            <Button variant="primary" size="sm" onClick={onUpload} disabled={uploading || problem !== null}>
              {uploading ? "Uploading…" : "Upload & analyse"}
            </Button>
          </div>
        </div>
        {problem ? <p className="mt-3 text-xs font-medium text-negative" role="alert">{problem}</p> : null}
      </div>
    );
  }

  return (
    <label
      htmlFor={inputId}
      onDragOver={(e) => {
        e.preventDefault();
        setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={handleDrop}
      className={cn(
        "flex cursor-pointer flex-col items-center justify-center rounded-lg border border-dashed px-6 py-10 text-center transition-colors",
        dragging ? "border-accent bg-blue-50/60" : "border-border-strong bg-surface-muted hover:bg-muted/60",
      )}
    >
      <UploadCloud className="mb-3 size-6 text-muted-foreground" aria-hidden="true" />
      <p className="text-sm font-medium">Drag and drop a CSV or Excel file, or <span className="text-accent underline-offset-4 hover:underline">browse</span></p>
      <p className="mt-1 text-xs text-muted-foreground">
        CSV or Excel (.xlsx, first sheet) up to 10 MB · first row must be column names
      </p>
      <input
        ref={inputRef}
        id={inputId}
        type="file"
        accept=".csv,text/csv,.xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        className="sr-only"
        onChange={(e) => {
          const selected = e.target.files?.[0];
          if (selected) onSelect(selected);
          if (inputRef.current) inputRef.current.value = "";
        }}
      />
    </label>
  );
}
