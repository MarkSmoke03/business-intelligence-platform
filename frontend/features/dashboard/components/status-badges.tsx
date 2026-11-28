import { CircleAlert, CircleCheck, CircleDashed, CircleMinus, CircleX, Clock, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { StockStatus, TransactionStatus } from "@/types/api";

export function StockStatusBadge({ status }: { status: StockStatus }) {
  if (status === "out_of_stock") {
    return (
      <Badge tone="critical">
        <CircleX aria-hidden="true" />
        Out of stock
      </Badge>
    );
  }
  if (status === "low_stock") {
    return (
      <Badge tone="warning">
        <TriangleAlert aria-hidden="true" />
        Low stock
      </Badge>
    );
  }
  return (
    <Badge tone="neutral">
      <CircleCheck aria-hidden="true" />
      In stock
    </Badge>
  );
}

const TRANSACTION = {
  paid: { tone: "good", icon: CircleCheck, label: "Paid" },
  partially_paid: { tone: "info", icon: CircleDashed, label: "Part-paid" },
  unpaid: { tone: "neutral", icon: Clock, label: "Awaiting payment" },
  overdue: { tone: "critical", icon: CircleAlert, label: "Overdue" },
  cancelled: { tone: "neutral", icon: CircleMinus, label: "Cancelled" },
} as const;

export function TransactionStatusBadge({ status }: { status: TransactionStatus }) {
  const config = TRANSACTION[status];
  const Icon = config.icon;
  return (
    <Badge tone={config.tone}>
      <Icon aria-hidden="true" />
      {config.label}
    </Badge>
  );
}
