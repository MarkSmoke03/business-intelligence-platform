import { CircleAlert, Inbox } from "lucide-react";
import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export function EmptyState({
  title,
  description,
  icon,
  className,
}: {
  title: string;
  description?: ReactNode;
  icon?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("flex flex-col items-center justify-center px-6 py-10 text-center", className)}>
      <div className="mb-3 flex size-9 items-center justify-center rounded-md border border-border bg-surface-muted text-muted-foreground">
        {icon ?? <Inbox className="size-4" />}
      </div>
      <p className="text-sm font-medium text-foreground">{title}</p>
      {description ? <p className="mt-1 max-w-sm text-xs text-muted-foreground">{description}</p> : null}
    </div>
  );
}

export function ErrorState({
  title = "This section could not be loaded",
  message,
  className,
  action,
}: {
  title?: string;
  message: string;
  className?: string;
  action?: ReactNode;
}) {
  return (
    <div role="alert" className={cn("flex items-start gap-3 px-5 py-6", className)}>
      <CircleAlert className="mt-0.5 size-4 shrink-0 text-status-critical" aria-hidden="true" />
      <div className="min-w-0">
        <p className="text-sm font-medium text-foreground">{title}</p>
        <p className="mt-0.5 text-xs break-words text-muted-foreground">{message}</p>
        {action ? <div className="mt-3">{action}</div> : null}
      </div>
    </div>
  );
}
