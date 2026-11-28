"use client";

import { Building2, Check, ChevronsUpDown } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Business } from "@/types/api";

type Props = { businesses: Pick<Business, "id" | "name" | "city">[]; activeId: string };

/**
 * Lists the businesses the signed-in user can access. A user currently belongs to exactly one
 * business, so this shows a single entry; switching becomes meaningful with multi-business
 * membership.
 */
export function BusinessSelect({ businesses, activeId }: Props) {
  const active = businesses.find((b) => b.id === activeId);
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="flex h-9 max-w-56 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-sm shadow-card hover:bg-muted"
        aria-label="Business"
      >
        <Building2 className="size-4 shrink-0 text-muted-foreground" />
        <span className="truncate font-medium">{active?.name ?? "Business"}</span>
        <ChevronsUpDown className="size-3.5 shrink-0 text-subtle-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>Your businesses</DropdownMenuLabel>
        {businesses.map((b) => (
          <DropdownMenuItem key={b.id} className="justify-between">
            <div className="min-w-0">
              <p className="truncate">{b.name}</p>
              <p className="text-xs text-muted-foreground">{b.city}</p>
            </div>
            {b.id === activeId ? <Check className="text-foreground" /> : null}
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
