import { Check, Lock } from "lucide-react";

import { cn } from "@/lib/utils";

export type StepState = "complete" | "current" | "upcoming" | "unavailable";

export type Step = { key: string; label: string; hint: string; state: StepState };

export function Stepper({ steps }: { steps: Step[] }) {
  return (
    <ol className="grid grid-cols-2 gap-x-4 gap-y-3 sm:grid-cols-4 xl:grid-cols-7">
      {steps.map((step, index) => (
        <li key={step.key} className="flex items-start gap-2.5" aria-current={step.state === "current" ? "step" : undefined}>
          <span
            className={cn(
              "mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full border text-[11px] font-semibold",
              step.state === "complete" && "border-primary bg-primary text-primary-foreground",
              step.state === "current" && "border-primary bg-surface text-foreground ring-2 ring-primary/10",
              step.state === "upcoming" && "border-border bg-surface text-subtle-foreground",
              step.state === "unavailable" && "border-dashed border-border-strong bg-surface-muted text-subtle-foreground",
            )}
          >
            {step.state === "complete" ? (
              <Check className="size-3.5" aria-label="Complete" />
            ) : step.state === "unavailable" ? (
              <Lock className="size-3" aria-label="Not yet available" />
            ) : (
              index + 1
            )}
          </span>
          <div className="min-w-0">
            <p className={cn("text-xs font-medium", step.state === "upcoming" || step.state === "unavailable" ? "text-muted-foreground" : "text-foreground")}>
              {step.label}
            </p>
            <p className="text-[11px] leading-snug text-subtle-foreground">{step.hint}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
