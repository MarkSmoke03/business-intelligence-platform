import "server-only";

import { apiGet } from "@/lib/api/server";
import type {
  CustomerProfile,
  CustomersResponse,
  FinanceOverview,
  InventoryOverview,
  PeriodPreset,
  SalesOverview,
} from "@/types/api";

const base = (businessId: string) => `/businesses/${businessId}`;

export const sectionsApi = {
  sales: (businessId: string, period: PeriodPreset) =>
    apiGet<SalesOverview>(`${base(businessId)}/sales/overview`, { period }),
  finance: (businessId: string, period: PeriodPreset) =>
    apiGet<FinanceOverview>(`${base(businessId)}/finance/overview`, { period }),
  inventory: (businessId: string, period: PeriodPreset) =>
    apiGet<InventoryOverview>(`${base(businessId)}/inventory/overview`, { period }),
  customers: (businessId: string, period: PeriodPreset) =>
    apiGet<CustomersResponse>(`${base(businessId)}/customers`, { period }),
  customer: (businessId: string, customerId: string) =>
    apiGet<CustomerProfile>(`${base(businessId)}/customers/${customerId}`),
};
