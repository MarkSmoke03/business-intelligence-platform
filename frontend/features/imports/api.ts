import { apiClient } from "@/lib/api/client";
import type { DataImportDetail, DataImportSummary, ImportTarget } from "@/types/api";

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
  remove: (businessId: string, id: string) => apiClient.delete(`${base(businessId)}/${id}`),
};

export const MAX_FILE_BYTES = 10 * 1024 * 1024;

/** Client-side pre-checks; the server re-validates everything. */
export function precheckFile(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".xlsx") || name.endsWith(".xls")) {
    return "Excel files are not supported yet. Save the sheet as CSV (File → Save As → CSV) and upload that.";
  }
  if (!name.endsWith(".csv")) return "Only .csv files can be imported at the moment.";
  if (file.size === 0) return "This file is empty.";
  if (file.size > MAX_FILE_BYTES) return "This file is larger than the 10 MB limit.";
  return null;
}
