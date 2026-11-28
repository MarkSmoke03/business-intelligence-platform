import { CircleAlert, CircleCheck, CircleX, FileCheck2, Loader, Upload } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { ImportStatus } from "@/types/api";

const STATUS = {
  uploaded: { tone: "info", icon: Upload, label: "Uploaded" },
  validated: { tone: "good", icon: CircleCheck, label: "Validated" },
  validation_failed: { tone: "warning", icon: CircleAlert, label: "Has errors" },
  processing: { tone: "info", icon: Loader, label: "Processing" },
  completed: { tone: "good", icon: FileCheck2, label: "Completed" },
  failed: { tone: "critical", icon: CircleX, label: "Unreadable" },
} as const;

export function ImportStatusBadge({ status }: { status: ImportStatus }) {
  const config = STATUS[status];
  const Icon = config.icon;
  return (
    <Badge tone={config.tone}>
      <Icon aria-hidden="true" />
      {config.label}
    </Badge>
  );
}
