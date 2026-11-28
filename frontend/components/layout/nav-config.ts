import {
  BarChart3,
  FileText,
  LayoutDashboard,
  Package,
  Settings,
  Upload,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

import type { PeriodPreset } from "@/types/api";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  /** Shown as the page subtitle in the header. */
  description: string;
};

export const NAV_SECTIONS: { label: string; items: NavItem[] }[] = [
  {
    label: "Analytics",
    items: [
      { href: "/", label: "Overview", icon: LayoutDashboard, description: "Business performance at a glance" },
      { href: "/sales", label: "Sales", icon: BarChart3, description: "Revenue, orders and product performance" },
      { href: "/finance", label: "Finance", icon: Wallet, description: "Revenue, expenses, receivables and cash flow" },
      { href: "/inventory", label: "Inventory", icon: Package, description: "Stock levels, value and movement" },
      { href: "/customers", label: "Customers", icon: Users, description: "Profiles, balances and customer performance" },
    ],
  },
  {
    label: "Data",
    items: [
      { href: "/imports", label: "Data Imports", icon: Upload, description: "Upload, validate and review business data" },
      { href: "/reports", label: "Reports", icon: FileText, description: "Business reports and exportable summaries" },
    ],
  },
];

export const SETTINGS_ITEM: NavItem = {
  href: "/settings",
  label: "Settings",
  icon: Settings,
  description: "Business profile and preferences",
};

export const ALL_NAV_ITEMS: NavItem[] = [...NAV_SECTIONS.flatMap((s) => s.items), SETTINGS_ITEM];

export function navItemFor(pathname: string): NavItem | undefined {
  if (pathname === "/") return ALL_NAV_ITEMS[0];
  return ALL_NAV_ITEMS.find((item) => item.href !== "/" && pathname.startsWith(item.href));
}

/**
 * Routes whose content depends on the reporting period selector, with each page's default
 * period (finance reads best over a year, customers over a quarter).
 */
export const PERIOD_DEFAULTS: Record<string, PeriodPreset> = {
  "/": "30d",
  "/sales": "30d",
  "/finance": "12m",
  "/inventory": "30d",
  "/customers": "90d",
  "/reports": "30d",
};
