"use client";

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import type { ImportTarget, ImportTargetSpec } from "@/types/api";

const NOT_MAPPED = "__not_mapped__";

type Props = {
  targets: ImportTargetSpec[];
  target: ImportTarget;
  onTargetChange: (target: ImportTarget) => void;
  columns: string[];
  sample: Record<string, string> | undefined;
  mapping: Record<string, string>;
  onMappingChange: (mapping: Record<string, string>) => void;
  disabled?: boolean;
};

export function MappingForm({ targets, target, onTargetChange, columns, sample, mapping, onMappingChange, disabled }: Props) {
  const spec = targets.find((t) => t.target === target);

  return (
    <div className="flex flex-col gap-5">
      <div className="max-w-sm">
        <label className="mb-1.5 block text-xs font-medium text-muted-foreground" htmlFor="import-target">
          What does this file contain?
        </label>
        <Select value={target} onValueChange={(v) => onTargetChange(v as ImportTarget)} disabled={disabled}>
          <SelectTrigger id="import-target">
            <SelectValue />
          </SelectTrigger>
          <SelectContent>
            {targets.map((t) => (
              <SelectItem key={t.target} value={t.target}>
                {t.label}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        {spec ? <p className="mt-1.5 text-xs text-muted-foreground">{spec.description}</p> : null}
      </div>

      {spec ? (
        <div className="overflow-x-auto rounded-md border border-border">
          <table className="w-full text-sm">
            <thead className="bg-surface-muted text-xs text-muted-foreground">
              <tr>
                <th className="px-3 py-2 text-left font-medium">LedgerLens field</th>
                <th className="px-3 py-2 text-left font-medium">Column in your file</th>
                <th className="px-3 py-2 text-left font-medium">First value</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {spec.fields.map((field) => {
                const column = mapping[field.name];
                return (
                  <tr key={field.name}>
                    <td className="px-3 py-2 align-top">
                      <p className="font-medium">
                        {field.label}
                        {field.required ? <span className="ml-1 text-negative" aria-label="required">*</span> : null}
                      </p>
                      <p className="text-xs text-muted-foreground">
                        {field.type === "choice" ? `One of: ${field.choices.join(", ")}` : field.type}
                        {field.unique ? " · must be unique" : ""}
                      </p>
                    </td>
                    <td className="w-64 px-3 py-2 align-top">
                      <Select
                        value={column ?? NOT_MAPPED}
                        disabled={disabled}
                        onValueChange={(value) => {
                          const next = { ...mapping };
                          if (value === NOT_MAPPED) delete next[field.name];
                          else next[field.name] = value;
                          onMappingChange(next);
                        }}
                      >
                        <SelectTrigger aria-label={`Column for ${field.label}`} className="h-8">
                          <SelectValue />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value={NOT_MAPPED}>— Not mapped —</SelectItem>
                          {columns.map((c) => (
                            <SelectItem key={c} value={c}>
                              {c}
                            </SelectItem>
                          ))}
                        </SelectContent>
                      </Select>
                    </td>
                    <td className="max-w-56 truncate px-3 py-2 align-top text-xs text-muted-foreground">
                      {column && sample ? sample[column] || "—" : "—"}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      ) : null}
    </div>
  );
}

export function missingRequired(spec: ImportTargetSpec | undefined, mapping: Record<string, string>): string[] {
  return spec ? spec.fields.filter((f) => f.required && !mapping[f.name]).map((f) => f.label) : [];
}
