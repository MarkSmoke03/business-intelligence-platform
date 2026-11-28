"use client";

import { usePathname } from "next/navigation";

import { navItemFor } from "@/components/layout/nav-config";

export function PageTitle() {
  const item = navItemFor(usePathname());
  return (
    <div className="min-w-0">
      <h1 className="truncate text-[15px] font-semibold text-foreground">{item?.label ?? "LedgerLens"}</h1>
      {item ? (
        <p className="hidden truncate text-xs text-muted-foreground md:block">{item.description}</p>
      ) : null}
    </div>
  );
}
