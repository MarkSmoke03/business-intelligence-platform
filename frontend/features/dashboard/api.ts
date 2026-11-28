import "server-only";

import { apiGet } from "@/lib/api/server";
import type {
  ExpenseBreakdownResponse,
  Granularity,
  InventoryHealthResponse,
  KpisResponse,
  PeriodPreset,
  ReceivablesResponse,
  RevenueTrendResponse,
  TopProductsResponse,
  TransactionStatus,
  TransactionsResponse,
} from "@/types/api";

const base = (businessId: string) => `/businesses/${businessId}/dashboard`;

export type DashboardParams = { businessId: string; period: PeriodPreset };
export type TransactionFilterValues = { status?: TransactionStatus; q?: string };

export const dashboardApi = {
  kpis: ({ businessId, period }: DashboardParams) =>
    apiGet<KpisResponse>(`${base(businessId)}/kpis`, { period }),
  revenueTrend: ({ businessId, period }: DashboardParams, granularity?: Granularity) =>
    apiGet<RevenueTrendResponse>(`${base(businessId)}/revenue-trend`, { period, granularity }),
  expenses: ({ businessId, period }: DashboardParams) =>
    apiGet<ExpenseBreakdownResponse>(`${base(businessId)}/expenses`, { period }),
  topProducts: ({ businessId, period }: DashboardParams, limit = 8) =>
    apiGet<TopProductsResponse>(`${base(businessId)}/top-products`, { period, limit }),
  receivables: ({ businessId, period }: DashboardParams) =>
    apiGet<ReceivablesResponse>(`${base(businessId)}/receivables`, { period }),
  inventory: ({ businessId, period }: DashboardParams) =>
    apiGet<InventoryHealthResponse>(`${base(businessId)}/inventory`, { period }),
  transactions: (
    { businessId, period }: DashboardParams,
    page: number,
    pageSize = 10,
    filters: TransactionFilterValues = {},
  ) =>
    apiGet<TransactionsResponse>(`${base(businessId)}/transactions`, {
      period,
      page,
      page_size: pageSize,
      status: filters.status,
      q: filters.q,
    }),
};
