import { apiClient } from "@/lib/api/client";
import type {
  DataImportDetail,
  DataImportSummary,
  DuplicatePolicy,
  ImportPlan,
  ImportTarget,
} from "@/types/api";

const base = (businessId: string) => `/businesses/${businessId}/imports`;

export const importsApi = {
  list: (businessId: string) => apiClient.get<DataImportSummary[]>(base(businessId)),
  get: (businessId: string, id: string) => apiClient.get<DataImportDetail>(`${base(businessId)}/${id}`),
  upload: (businessId: string, file: File) => apiClient.upload<DataImportDetail>(base(businessId), file),
  validate: (businessId: string, id: string, target: ImportTarget, mapping: Record<string, string>) =>
    apiClient.postJson<DataImportDetail>(`${base(businessId)}/${id}/validate`, {
      target_entity: target,
      column_mapping: mapping,
    }),
  plan: (businessId: string, id: string, policy: DuplicatePolicy) =>
    apiClient.postJson<ImportPlan>(`${base(businessId)}/${id}/plan`, { duplicate_policy: policy }),
  process: (businessId: string, id: string, policy: DuplicatePolicy, skipInvalidRows: boolean) =>
    apiClient.postJson<DataImportDetail>(`${base(businessId)}/${id}/process`, {
      duplicate_policy: policy,
      skip_invalid_rows: skipInvalidRows,
    }),
  remove: (businessId: string, id: string) => apiClient.delete(`${base(businessId)}/${id}`),
};

export const MAX_FILE_BYTES = 10 * 1024 * 1024;

/** Client-side pre-checks; the server re-validates everything. */
export function precheckFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".xls")) {
    return "The old Excel 97–2003 (.xls) format isn't supported. Save it as .xlsx or CSV.";
  }
  if (!name.endsWith(".csv") && !name.endsWith(".xlsx")) return "Only .csv and .xlsx files can be imported.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_BYTES) return "This file is larger than the 10 MB limit.";
  return null;
}
