"use client";

import { Loader } from "lucide-react";

import { ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { OutcomeCounts, OutcomeTable } from "@/features/imports/components/outcomes";
import { formatInteger } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { DuplicatePolicy, ImportPlan, ImportTargetSpec } from "@/types/api";

const POLICY_TEXT: Record<DuplicatePolicy, { label: string; help: string }> = {
  skip: { label: "Skip them", help: "Existing records are left exactly as they are." },
  update: {
    label: "Update them",
    help: "Mapped columns overwrite existing values. Empty cells never erase existing data.",
  },
  import_anyway: {
    label: "Import them anyway",
    help: "Creates a new record even when an identical one exists.",
  },
};

type Props = {
  spec: ImportTargetSpec;
  policy: DuplicatePolicy;
  onPolicyChange: (policy: DuplicatePolicy) => void;
  plan: ImportPlan | null;
  planError: string | null;
  planning: boolean;
  skipInvalid: boolean;
  onSkipInvalidChange: (value: boolean) => void;
  onProcess: () => void;
  processing: boolean;
};

export function ConfirmPanel(props: Props) {
  const { spec, policy, plan, planning, skipInvalid } = props;
  const writes = plan ? plan.counts.create + plan.counts.update : 0;
  const needsAck = (plan?.skipped_invalid_rows ?? 0) > 0;
  const canProcess = plan !== null && !planning && writes > 0 && (!needsAck || skipInvalid);

  return (
    <Card>
      <CardHeader
        title="Confirm"
        description="A dry run of this import against your current data — nothing has been written yet"
      />
      <CardBody className="flex flex-col gap-5">
        <fieldset>
          <legend className="text-xs font-medium text-muted-foreground">
            When a row matches an existing record
          </legend>
          <p className="mt-0.5 text-xs text-subtle-foreground">Match rule: {spec.duplicate_rule}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {spec.duplicate_policies.map((option) => (
              <label
                key={option}
                className={cn(
                  "flex max-w-xs cursor-pointer gap-2.5 rounded-md border px-3 py-2 text-sm",
                  option === policy ? "border-primary ring-1 ring-primary" : "border-border hover:bg-muted/50",
                )}
              >
                <input
                  type="radio"
                  name="duplicate-policy"
                  value={option}
                  checked={option === policy}
                  onChange={() => props.onPolicyChange(option)}
                  className="mt-0.5 accent-[var(--primary)]"
                  disabled={props.processing}
                />
                <span>
                  <span className="font-medium">{POLICY_TEXT[option].label}</span>
                  <span className="block text-xs text-muted-foreground">{POLICY_TEXT[option].help}</span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        {props.planError ? (
          <div className="rounded-md border border-red-200 bg-red-50">
            <ErrorState title="The preview could not be prepared" message={props.planError} className="py-3" />
          </div>
        ) : plan === null ? (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader className="size-4 animate-spin" aria-hidden="true" /> Preparing preview…
          </p>
        ) : (
          <div className={cn("flex flex-col gap-4", planning && "opacity-60")} aria-busy={planning}>
            <OutcomeCounts counts={plan.counts} invalidRows={plan.skipped_invalid_rows} tense="future" />
            {plan.rows.length > 0 ? <OutcomeTable rows={plan.rows} tense="future" /> : null}
            {plan.rows_truncated ? (
              <p className="text-xs text-muted-foreground">Showing the first {plan.rows.length} rows.</p>
            ) : null}
          </div>
        )}

        <div className="flex flex-col gap-3 border-t border-border pt-4">
          {needsAck ? (
            <label className="flex items-start gap-2 text-sm">
              <input
                type="checkbox"
                checked={skipInvalid}
                onChange={(e) => props.onSkipInvalidChange(e.target.checked)}
                className="mt-0.5 accent-[var(--primary)]"
                disabled={props.processing}
              />
              <span>
                Skip the {formatInteger(plan?.skipped_invalid_rows ?? 0)} row(s) with errors and import the rest.
                <span className="block text-xs text-muted-foreground">
                  Or fix them in the file and upload it again to import everything.
                </span>
              </span>
            </label>
          ) : null}
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="primary" onClick={props.onProcess} disabled={!canProcess || props.processing}>
              {props.processing ? "Importing…" : `Import ${formatInteger(writes)} record${writes === 1 ? "" : "s"}`}
            </Button>
            <p className="text-xs text-muted-foreground">
              {plan && writes === 0
                ? "Nothing to import: every valid row already exists."
                : "All rows are written in one transaction — if anything fails, nothing is saved."}
            </p>
          </div>
        </div>
      </CardBody>
    </Card>
  );
}
