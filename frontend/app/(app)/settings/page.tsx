import type { Metadata } from "next";

import { Badge } from "@/components/ui/badge";
import { Card, CardBody, CardHeader } from "@/components/ui/card";
import { BusinessProfileForm } from "@/features/settings/business-profile-form";
import { ChangePasswordForm } from "@/features/settings/change-password-form";
import { titleCase } from "@/lib/format";
import { getWorkspace } from "@/lib/workspace";

export const metadata: Metadata = { title: "Settings" };

const ROLE_RIGHTS: Record<string, string> = {
  owner: "Full access, including business settings.",
  manager: "View everything and import data.",
  analyst: "View everything and import data.",
  viewer: "Read-only access to dashboards and reports.",
};

export default async function SettingsPage() {
  const { business, user } = await getWorkspace();
  const isOwner = user.role === "owner";

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6">
      <Card>
        <CardHeader
          title="Business profile"
          description="Company details and regional preferences"
          action={isOwner ? null : <Badge>Read-only</Badge>}
        />
        <CardBody>
          <BusinessProfileForm business={business} editable={isOwner} />
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Your account" />
        <CardBody className="flex flex-col gap-1 text-sm">
          <p className="font-medium">{user.full_name}</p>
          <p className="text-muted-foreground">{user.email}</p>
          <p className="mt-2 flex items-center gap-2">
            <Badge tone="info">{titleCase(user.role)}</Badge>
            <span className="text-xs text-muted-foreground">{ROLE_RIGHTS[user.role]}</span>
          </p>
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Change password" description="Changing your password signs out your other devices" />
        <CardBody>
          <ChangePasswordForm />
        </CardBody>
      </Card>
    </div>
  );
}
