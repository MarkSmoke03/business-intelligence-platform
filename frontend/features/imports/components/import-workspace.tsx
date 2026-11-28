"use client";

import { Copy, Lock, RotateCcw } from "lucide-react";
import { useState } from "react";

import { ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { importsApi, precheckFile } from "@/features/imports/api";
import { ConfirmPanel } from "@/features/imports/components/confirm-panel";
import { ColumnProfiles, PreviewRows } from "@/features/imports/components/data-preview";
import { Dropzone } from "@/features/imports/components/dropzone";
import { ImportHistory } from "@/features/imports/components/import-history";
import { ImportStatusBadge } from "@/features/imports/components/import-status-badge";
import { MappingForm, missingRequired } from "@/features/imports/components/mapping-form";
import { ReviewPanel } from "@/features/imports/components/review-panel";
import { Stepper, type Step } from "@/features/imports/components/stepper";
import { ValidationResults } from "@/features/imports/components/validation-results";
import { errorMessage } from "@/lib/api/errors";
import { formatDateTime, formatFileSize, formatInteger } from "@/lib/format";
import type {
  DataImportDetail,
  DataImportSummary,
  DuplicatePolicy,
  ImportPlan,
  ImportTarget,
  ImportTargetSpec,
} from "@/types/api";

type Props = {
  businessId: string;
  targets: ImportTargetSpec[];
  initialHistory: DataImportSummary[];
  /** Viewers can look at imports but not upload, validate, process or delete. */
  readOnly?: boolean;
};

const DELIMITER_LABEL: Record<string, string> = { ",": "Comma", ";": "Semicolon", "\t": "Tab", "|": "Pipe" };

function sameMapping(a: Record<string, string> | null, b: Record<string, string>): boolean {
  const left = a ?? {};
  const keys = new Set([...Object.keys(left), ...Object.keys(b)]);
  return [...keys].every((k) => left[k] === b[k]);
}

/** Validation passed far enough to be imported: the mapping itself has no errors. */
function isConfirmable(detail: DataImportDetail | null): boolean {
  return (
    detail !== null &&
    (detail.status === "validated" || detail.status === "validation_failed") &&
    detail.validated_at !== null &&
    (detail.valid_rows ?? 0) > 0 &&
    !detail.errors.some((e) => e.row_number === null)
  );
}

function fileDescription(detail: DataImportDetail, columnCount: number): string {
  const parts = [formatFileSize(detail.file_size_bytes)];
  if (detail.status !== "failed") {
    parts.push(`${formatInteger(detail.total_rows)} data rows`, `${columnCount} columns`);
    if (detail.file_format === "xlsx") {
      parts.push(`Excel sheet “${detail.sheet_name ?? "first"}”`);
    } else {
      parts.push(`${DELIMITER_LABEL[detail.delimiter ?? ","] ?? "Unknown"}-separated`);
      parts.push(detail.encoding === "cp1252" ? "Windows-1252" : "UTF-8");
    }
  }
  return parts.join(" · ");
}

export function ImportWorkspace({ businessId, targets, initialHistory, readOnly = false }: Props) {
  const [history, setHistory] = useState(initialHistory);
  const [file, setFile] = useState<File | null>(null);
  const [fileProblem, setFileProblem] = useState<string | null>(null);
  const [detail, setDetail] = useState<DataImportDetail | null>(null);
  const [target, setTarget] = useState<ImportTarget>(targets[0]?.target ?? "expenses");
  const [mapping, setMapping] = useState<Record<string, string>>({});
  const [policy, setPolicy] = useState<DuplicatePolicy>("skip");
  const [plan, setPlan] = useState<ImportPlan | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);
  const [planning, setPlanning] = useState(false);
  const [skipInvalid, setSkipInvalid] = useState(false);
  const [busy, setBusy] = useState<"upload" | "validate" | "open" | "process" | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const specFor = (t: ImportTarget) => targets.find((s) => s.target === t);
  const refreshHistory = async () => setHistory(await importsApi.list(businessId));

  async function loadPlan(importId: string, nextPolicy: DuplicatePolicy) {
    setPlanning(true);
    setPlanError(null);
    try {
      setPlan(await importsApi.plan(businessId, importId, nextPolicy));
    } catch (e) {
      setPlan(null);
      setPlanError(errorMessage(e));
    } finally {
      setPlanning(false);
    }
  }

  /** Make `next` the import on screen and reset everything derived from the previous one. */
  function adopt(next: DataImportDetail) {
    const nextTarget = next.target_entity ?? target;
    const nextPolicy = next.processing_summary?.duplicate_policy ?? specFor(nextTarget)?.duplicate_policies[0] ?? "skip";
    setDetail(next);
    setTarget(nextTarget);
    setMapping(next.column_mapping ?? next.suggested_mappings[nextTarget] ?? {});
    setPolicy(nextPolicy);
    setPlan(null);
    setPlanError(null);
    setSkipInvalid(false);
    if (isConfirmable(next)) void loadPlan(next.id, nextPolicy);
  }

  async function run(kind: NonNullable<typeof busy>, action: () => Promise<void>) {
    setBusy(kind);
    setError(null);
    try {
      await action();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(null);
    }
  }

  const upload = () =>
    run("upload", async () => {
      if (!file) return;
      adopt(await importsApi.upload(businessId, file));
      setFile(null);
      await refreshHistory();
    });

  const validate = () =>
    run("validate", async () => {
      if (!detail) return;
      adopt(await importsApi.validate(businessId, detail.id, target, mapping));
      await refreshHistory();
    });

  const process = () =>
    run("process", async () => {
      if (!detail) return;
      adopt(await importsApi.process(businessId, detail.id, policy, skipInvalid));
      await refreshHistory();
    });

  const open = (id: string) =>
    run("open", async () => {
      adopt(await importsApi.get(businessId, id));
      setFile(null);
    });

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
    setPlan(null);
    setError(null);
  }

  const columns = detail?.detected_columns.map((c) => c.name) ?? [];
  const spec = specFor(target);
  const missing = missingRequired(spec, mapping);
  const readable = detail !== null && detail.status !== "failed";
  const completed = detail?.status === "completed";
  // Results describe the mapping they were produced with; a changed mapping needs re-validating.
  const resultsCurrent =
    detail?.validated_at != null && detail.target_entity === target && sameMapping(detail.column_mapping, mapping);
  const confirmable = isConfirmable(detail) && resultsCurrent;

  const state = (done: boolean, active: boolean): Step["state"] =>
    done ? "complete" : active ? "current" : "upcoming";
  const steps: Step[] = [
    { key: "upload", label: "Upload", hint: "CSV or Excel file", state: state(detail !== null, true) },
    { key: "preview", label: "Preview", hint: "Rows and columns", state: state(readable, false) },
    {
      key: "validate", label: "Validate", hint: "File structure check",
      state: detail?.status === "failed" ? "current" : state(readable, false),
    },
    { key: "map", label: "Map columns", hint: "Match and check rows", state: state(Boolean(detail?.validated_at), readable && !completed) },
    { key: "confirm", label: "Confirm", hint: "Preview the outcome", state: state(completed, confirmable) },
    { key: "process", label: "Process", hint: "Write the records", state: state(completed, confirmable && plan !== null) },
    { key: "review", label: "Review results", hint: "What changed", state: state(completed, false) },
  ];

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader
          title="Import data"
          description="Upload a spreadsheet export, check it, map it to LedgerLens records and import it"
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
          <Stepper steps={steps} />

          {error ? (
            <div className="rounded-md border border-red-200 bg-red-50">
              <ErrorState title="That didn't work" message={error} className="py-3" />
            </div>
          ) : null}

          {readOnly && !detail ? (
            <p className="flex items-start gap-2 rounded-md border border-border bg-surface-muted px-4 py-3 text-sm text-muted-foreground">
              <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              Your role (viewer) is read-only. You can open past imports below to see their results; ask an owner,
              manager or analyst to import data.
            </p>
          ) : !detail ? (
            <Dropzone
              file={file}
              onSelect={(selected) => {
                setFile(selected);
                setFileProblem(precheckFile(selected));
                setError(null);
              }}
              onClear={() => setFile(null)}
              onUpload={upload}
              uploading={busy === "upload"}
              problem={fileProblem}
            />
          ) : (
            <section aria-labelledby="file-heading" className="rounded-md border border-border px-4 py-3">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="min-w-0">
                  <h3 id="file-heading" className="truncate text-sm font-medium">
                    {detail.original_filename}
                  </h3>
                  <p className="text-xs text-muted-foreground">{fileDescription(detail, columns.length)}</p>
                </div>
                <ImportStatusBadge status={detail.status} />
              </div>
              {detail.status === "failed" ? (
                <p className="mt-3 text-sm text-negative" role="alert">
                  The file could not be read: {detail.failure_reason} Fix the file and upload it again.
                </p>
              ) : null}
              {detail.duplicate_of && !completed ? (
                <p className="mt-3 flex items-start gap-2 rounded-md bg-amber-50 px-3 py-2 text-xs text-status-warning-text">
                  <Copy className="mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
                  This exact file was uploaded before ({detail.duplicate_of.original_filename},{" "}
                  {formatDateTime(detail.duplicate_of.created_at)}
                  {detail.duplicate_of.status === "completed" ? ", already imported" : ""}). Rows that already
                  exist will be detected as duplicates.
                </p>
              ) : null}
            </section>
          )}
        </CardBody>
      </Card>

      {readable && detail ? (
        <>
          <Card>
            <CardHeader
              title="Preview"
              description={`Detected columns and the first ${detail.preview_rows.length} rows, exactly as read from the file`}
            />
            <CardBody className="flex flex-col gap-4">
              <ColumnProfiles columns={detail.detected_columns} totalRows={detail.total_rows} />
              <PreviewRows columns={columns} rows={detail.preview_rows} />
            </CardBody>
          </Card>

          {!completed && !readOnly ? (
            <Card>
              <CardHeader title="Map columns" description="Suggestions are based on your column names — check them before validating" />
              <CardBody className="flex flex-col gap-4">
                <MappingForm
                  targets={targets}
                  target={target}
                  onTargetChange={(next) => {
                    setTarget(next);
                    setMapping(detail.suggested_mappings[next] ?? {});
                    setPolicy(specFor(next)?.duplicate_policies[0] ?? "skip");
                  }}
                  columns={columns}
                  sample={detail.preview_rows[0]}
                  mapping={mapping}
                  onMappingChange={setMapping}
                  disabled={busy === "validate" || busy === "process"}
                />
                <div className="flex flex-wrap items-center gap-3">
                  <Button
                    variant={resultsCurrent ? "secondary" : "primary"}
                    onClick={validate}
                    disabled={busy !== null || missing.length > 0}
                  >
                    {busy === "validate" ? "Validating…" : resultsCurrent ? "Validate again" : "Validate all rows"}
                  </Button>
                  <p className="text-xs text-muted-foreground">
                    {missing.length > 0
                      ? `Map the required fields first: ${missing.join(", ")}.`
                      : "Checks every row. Your business data is not changed."}
                  </p>
                </div>
              </CardBody>
            </Card>
          ) : null}

          {detail.validated_at && (!completed || (detail.invalid_rows ?? 0) > 0) ? (
            <Card>
              <CardHeader
                title="Validation results"
                description={
                  completed
                    ? "Rows with these problems were not imported"
                    : resultsCurrent
                      ? "For the mapping above"
                      : "From the previous mapping — validate again to refresh"
                }
              />
              <CardBody>
                <ValidationResults detail={detail} />
              </CardBody>
            </Card>
          ) : null}

          {confirmable && spec && !readOnly ? (
            <ConfirmPanel
              spec={spec}
              policy={policy}
              onPolicyChange={(next) => {
                setPolicy(next);
                void loadPlan(detail.id, next);
              }}
              plan={plan}
              planError={planError}
              planning={planning}
              skipInvalid={skipInvalid}
              onSkipInvalidChange={setSkipInvalid}
              onProcess={process}
              processing={busy === "process"}
            />
          ) : null}

          {completed && detail.processing_summary ? (
            <ReviewPanel detail={detail} summary={detail.processing_summary} />
          ) : null}
        </>
      ) : null}

      <ImportHistory
        imports={history}
        activeId={detail?.id}
        onOpen={open}
        onDelete={remove}
        busyId={busyId}
        readOnly={readOnly}
      />
    </div>
  );
}
