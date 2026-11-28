"use client";

import { Lock, RotateCcw } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { importsApi, precheckFile } from "@/features/imports/api";
import { ColumnProfiles, PreviewRows } from "@/features/imports/components/data-preview";
import { Dropzone } from "@/features/imports/components/dropzone";
import { ImportHistory } from "@/features/imports/components/import-history";
import { ImportStatusBadge } from "@/features/imports/components/import-status-badge";
import { MappingForm, missingRequired } from "@/features/imports/components/mapping-form";
import { Stepper, type Step } from "@/features/imports/components/stepper";
import { ValidationResults } from "@/features/imports/components/validation-results";
import { errorMessage } from "@/lib/api/errors";
import { formatFileSize, formatInteger } from "@/lib/format";
import type { DataImportDetail, DataImportSummary, ImportTarget, ImportTargetSpec } from "@/types/api";

type Props = { businessId: string; targets: ImportTargetSpec[]; initialHistory: DataImportSummary[] };

const DELIMITER_LABEL: Record<string, string> = { ",": "Comma", ";": "Semicolon", "\t": "Tab", "|": "Pipe" };

function buildSteps(detail: DataImportDetail | null, hasFile: boolean): Step[] {
  const readable = detail !== null && detail.status !== "failed";
  const validated = detail?.validated_at != null;
  const state = (done: boolean, active: boolean) => (done ? "complete" : active ? "current" : "upcoming") as Step["state"];
  return [
    { key: "upload", label: "Upload", hint: "Choose a CSV file", state: state(detail !== null, !detail || hasFile) },
    { key: "preview", label: "Preview", hint: "Rows and columns", state: state(readable, false) },
    { key: "validate", label: "Validate", hint: "File structure check", state: detail?.status === "failed" ? "current" : state(readable, false) },
    { key: "map", label: "Map columns", hint: "Match your columns", state: state(validated, readable && !validated) },
    { key: "confirm", label: "Confirm", hint: "Check every row", state: state(detail?.status === "validated", validated && detail?.status !== "validated") },
    { key: "process", label: "Process", hint: "Planned — Phase 4", state: "unavailable" },
    { key: "review", label: "Review results", hint: "Planned — Phase 4", state: "unavailable" },
  ];
}

export function ImportWorkspace({ businessId, targets, initialHistory }: Props) {
  const [history, setHistory] = useState(initialHistory);
  const [file, setFile] = useState<File | null>(null);
  const [fileProblem, setFileProblem] = useState<string | null>(null);
  const [detail, setDetail] = useState<DataImportDetail | null>(null);
  const [target, setTarget] = useState<ImportTarget>(targets[0]?.target ?? "expenses");
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState<"upload" | "validate" | "open" | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refreshHistory = async () => setHistory(await importsApi.list(businessId));

  function adopt(next: DataImportDetail) {
    setDetail(next);
    const nextTarget = next.target_entity ?? target;
    setTarget(nextTarget);
    setMapping(next.column_mapping ?? next.suggested_mappings[nextTarget] ?? {});
  }

  function selectFile(selected: File) {
    setFile(selected);
    setFileProblem(precheckFile(selected));
    setError(null);
  }

  async function upload() {
    if (!file) return;
    setBusy("upload");
    setError(null);
    try {
      const created = await importsApi.upload(businessId, file);
      adopt(created);
      setFile(null);
      await refreshHistory();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  async function validate() {
    if (!detail) return;
    setBusy("validate");
    setError(null);
    try {
      adopt(await importsApi.validate(businessId, detail.id, target, mapping));
      await refreshHistory();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  async function open(id: string) {
    setBusy("open");
    setError(null);
    try {
      adopt(await importsApi.get(businessId, id));
      setFile(null);
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  async function remove(id: string) {
    if (!window.confirm("Delete this import and its uploaded file? This cannot be undone.")) return;
    setBusyId(id);
    try {
      await importsApi.remove(businessId, id);
      if (detail?.id === id) setDetail(null);
      await refreshHistory();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusyId(null);
    }
  }

  function startOver() {
    setDetail(null);
    setFile(null);
    setFileProblem(null);
    setError(null);
  }

  const columns = detail?.detected_columns.map((c) => c.name) ?? [];
  const spec = targets.find((t) => t.target === target);
  const missing = missingRequired(spec, mapping);
  const readable = detail !== null && detail.status !== "failed";
  // A changed mapping or target means the stored results describe a different configuration.
  const resultsCurrent =
    detail?.validated_at != null &&
    detail.target_entity === target &&
    JSON.stringify(detail.column_mapping ?? {}) === JSON.stringify(mapping);

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader
          title="Import data"
          description="Upload a spreadsheet export, check it, and map it to LedgerLens records"
          action={
            detail ? (
              <Button size="sm" variant="ghost" onClick={startOver}>
                <RotateCcw />
                New import
              </Button>
            ) : null
          }
        />
        <CardBody className="flex flex-col gap-6">
          <Stepper steps={buildSteps(detail, file !== null)} />

          {error ? (
            <div className="rounded-md border border-red-200 bg-red-50">
              <ErrorState title="That didn't work" message={error} className="py-3" />
            </div>
          ) : null}

          {!detail ? (
            <Dropzone
              file={file}
              onSelect={selectFile}
              onClear={() => setFile(null)}
              onUpload={upload}
              uploading={busy === "upload"}
              problem={fileProblem}
            />
          ) : (
            <section aria-labelledby="file-heading" className="rounded-md border border-border px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <h3 id="file-heading" className="truncate text-sm font-medium">{detail.original_filename}</h3>
                  <p className="text-xs text-muted-foreground">
                    {formatFileSize(detail.file_size_bytes)}
                    {readable
                      ? ` · ${formatInteger(detail.total_rows)} data rows · ${columns.length} columns · ${DELIMITER_LABEL[detail.delimiter ?? ","] ?? "Unknown"}-separated · ${detail.encoding === "cp1252" ? "Windows-1252" : "UTF-8"}`
                      : ""}
                  </p>
                </div>
                <ImportStatusBadge status={detail.status} />
              </div>
              {detail.status === "failed" ? (
                <p className="mt-3 text-sm text-negative" role="alert">
                  The file could not be read: {detail.failure_reason} Fix the file and upload it again.
                </p>
              ) : null}
            </section>
          )}
        </CardBody>
      </Card>

      {readable && detail ? (
        <>
          <Card>
            <CardHeader title="Preview" description={`Detected columns and the first ${detail.preview_rows.length} rows, exactly as read from the file`} />
            <CardBody className="flex flex-col gap-4">
              <ColumnProfiles columns={detail.detected_columns} totalRows={detail.total_rows} />
              <PreviewRows columns={columns} rows={detail.preview_rows} />
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Map columns" description="Suggestions are based on your column names — check them before validating" />
            <CardBody className="flex flex-col gap-4">
              <MappingForm
                targets={targets}
                target={target}
                onTargetChange={(next) => {
                  setTarget(next);
                  setMapping(detail.suggested_mappings[next] ?? {});
                }}
                columns={columns}
                sample={detail.preview_rows[0]}
                mapping={mapping}
                onMappingChange={setMapping}
                disabled={busy === "validate"}
              />
              <div className="flex flex-wrap items-center gap-3">
                <Button variant="primary" onClick={validate} disabled={busy === "validate" || missing.length > 0}>
                  {busy === "validate" ? "Validating…" : "Validate all rows"}
                </Button>
                {missing.length > 0 ? (
                  <p className="text-xs text-muted-foreground">Map the required fields first: {missing.join(", ")}.</p>
                ) : (
                  <p className="text-xs text-muted-foreground">Checks every row. Your business data is not changed.</p>
                )}
              </div>
            </CardBody>
          </Card>

          {detail.validated_at ? (
            <Card>
              <CardHeader
                title="Validation results"
                description={resultsCurrent ? "For the mapping above" : "From the previous mapping — validate again to refresh"}
              />
              <CardBody>
                <ValidationResults detail={detail} />
              </CardBody>
            </Card>
          ) : null}

          <Card>
            <CardHeader title="Process import" />
            <CardBody className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-start gap-3">
                <Lock className="mt-0.5 size-4 shrink-0 text-subtle-foreground" aria-hidden="true" />
                <p className="max-w-2xl text-sm text-muted-foreground">
                  Writing validated rows into LedgerLens (with duplicate detection against existing records) is
                  planned for Phase 4. <span className="font-medium text-foreground">No imported data has been saved
                  to your business records.</span>
                </p>
              </div>
              <Button variant="primary" disabled>
                {detail.valid_rows
                  ? `Process ${formatInteger(detail.valid_rows)} valid row${detail.valid_rows === 1 ? "" : "s"}`
                  : "Process rows"}
              </Button>
            </CardBody>
          </Card>
        </>
      ) : null}

      <ImportHistory imports={history} activeId={detail?.id} onOpen={open} onDelete={remove} busyId={busyId} />
    </div>
  );
}
