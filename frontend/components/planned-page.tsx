import { ArrowRight, Hammer } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

type Props = { title: string; summary: string; phase: string; planned: string[]; availableNow?: { label: string; href: string } };

/**
 * A deliberate "not built yet" page: states what is planned and where the related data
 * can already be seen, instead of showing placeholder charts.
 */
export function PlannedPage({ title, summary, phase, planned, availableNow }: Props) {
  return (
    <div className="mx-auto max-w-3xl">
      <Card className="p-6 sm:p-8">
        <div className="flex items-center gap-2">
          <Hammer className="size-4 text-muted-foreground" aria-hidden="true" />
          <Badge tone="neutral">Planned · {phase}</Badge>
        </div>
        <h2 className="mt-4 text-lg font-semibold tracking-tight">{title}</h2>
        <p className="mt-1.5 text-sm text-muted-foreground">{summary}</p>
        <h3 className="mt-6 text-xs font-medium tracking-wide text-subtle-foreground uppercase">What this page will include</h3>
        <ul className="mt-2 grid gap-2 text-sm sm:grid-cols-2">
          {planned.map((item) => (
            <li key={item} className="flex gap-2">
              <span className="mt-2 size-1 shrink-0 rounded-full bg-border-strong" aria-hidden="true" />
              {item}
            </li>
          ))}
        </ul>
        {availableNow ? (
          <div className="mt-8 flex flex-wrap items-center justify-between gap-3 border-t border-border pt-5">
            <p className="text-xs text-muted-foreground">The underlying data is already analysed on the Overview.</p>
            <Button asChild size="sm">
              <Link href={availableNow.href}>
                {availableNow.label}
                <ArrowRight />
              </Link>
            </Button>
          </div>
        ) : null}
      </Card>
    </div>
  );
}
