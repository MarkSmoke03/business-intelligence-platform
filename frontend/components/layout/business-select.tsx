"use client";

import { Building2, ChevronsUpDown } from "lucide-react";
import { useRouter } from "next/navigation";
import { useTransition } from "react";

import { selectBusiness } from "@/app/actions";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import type { Business } from "@/types/api";

type Props = { businesses: Pick<Business, "id" | "name" | "city">[]; activeId: string };

export function BusinessSelect({ businesses, activeId }: Props) {
  const router = useRouter();
  const [pending, startTransition] = useTransition();
  const active = businesses.find((b) => b.id === activeId);

  function onChange(id: string) {
    if (id === activeId) return;
    startTransition(async () => {
      await selectBusiness(id);
      router.refresh();
    });
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="flex h-9 max-w-56 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-sm shadow-card hover:bg-muted disabled:opacity-60"
        disabled={pending}
        aria-label="Select business"
      >
        <Building2 className="size-4 shrink-0 text-muted-foreground" />
        <span className="truncate font-medium">{active?.name ?? "Select business"}</span>
        <ChevronsUpDown className="size-3.5 shrink-0 text-subtle-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>Businesses</DropdownMenuLabel>
        <DropdownMenuRadioGroup value={activeId} onValueChange={onChange}>
          {businesses.map((b) => (
            <DropdownMenuRadioItem key={b.id} value={b.id}>
              <div className="min-w-0">
                <p className="truncate">{b.name}</p>
                <p className="text-xs text-muted-foreground">{b.city}</p>
              </div>
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
