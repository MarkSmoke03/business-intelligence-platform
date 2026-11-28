"use client";

import { CalendarDays, ChevronDown } from "lucide-react";
import { usePathname } from "next/navigation";

import { PERIOD_DEFAULTS } from "@/components/layout/nav-config";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { useSearchParamUpdater } from "@/hooks/use-search-param-updater";
import { PERIOD_PRESETS, parsePeriod } from "@/lib/period";
import { cn } from "@/lib/utils";

export function DateRangeSelect() {
  const pathname = usePathname();
  const { update, pending, searchParams } = useSearchParamUpdater();
  const fallback = PERIOD_DEFAULTS[pathname];
  if (!fallback) return null;

  const current = parsePeriod(searchParams.get("period") ?? undefined, fallback);
  const label = PERIOD_PRESETS.find((p) => p.value === current)?.label;

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label="Reporting period"
        className={cn(
          "flex h-9 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-sm shadow-card hover:bg-muted",
          pending && "opacity-70",
        )}
      >
        <CalendarDays className="size-4 text-muted-foreground" />
        <span className="font-medium whitespace-nowrap sm:hidden">{current.toUpperCase()}</span>
        <span className="hidden font-medium whitespace-nowrap sm:inline">{label}</span>
        <ChevronDown className="size-3.5 text-subtle-foreground" />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end">
        <DropdownMenuLabel>Compared with the previous period of equal length</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={current}
          // A new period changes the bucket options and the result set, so reset both.
          onValueChange={(value) => update({ period: value, granularity: null, page: null })}
        >
          {PERIOD_PRESETS.map((preset) => (
            <DropdownMenuRadioItem key={preset.value} value={preset.value}>
              {preset.label}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
