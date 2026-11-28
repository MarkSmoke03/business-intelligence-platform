import type { Metadata } from "next";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Settings" };

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"];

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="grid gap-1 py-3 sm:grid-cols-3 sm:gap-4">
      <dt className="text-sm text-muted-foreground">{label}</dt>
      <dd className="text-sm font-medium sm:col-span-2">{value}</dd>
    </div>
  );
}

export default async function SettingsPage() {
  const { business } = await getWorkspace();
  if (!business) return null;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <Card>
        <CardHeader title="Business profile" description="Read-only for now — editing arrives with authentication and roles" action={<Badge>Read-only</Badge>} />
        <CardBody>
          <dl className="divide-y divide-border">
            <Row label="Business name" value={business.name} />
            <Row label="Industry" value={business.industry} />
            <Row label="Head office" value={`${business.city}, Zambia`} />
          </dl>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Regional preferences" description="Used for currency, dates and the business day" />
        <CardBody>
          <dl className="divide-y divide-border">
            <Row label="Currency" value={`${business.currency_code} — Zambian Kwacha (K)`} />
            <Row label="Date format" value={business.date_format} />
            <Row label="Time zone" value={`${business.timezone} (UTC+2)`} />
            <Row label="Financial year starts" value={MONTHS[business.fiscal_year_start_month - 1]} />
          </dl>
        </CardBody>
      </Card>
    </div>
  );
}
