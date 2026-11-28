import { ErrorState } from "@/components/feedback";
import { Header } from "@/components/layout/header";
import { Logo } from "@/components/layout/logo";
import { Sidebar } from "@/components/layout/sidebar";
import { Badge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { apiGet } from "@/lib/api/server";
import { settle } from "@/lib/settle";
import { getWorkspace } from "@/lib/workspace";
import type { AlertsResponse } from "@/types/api";

export default async function AppLayout({ children }: { children: React.ReactNode }) {
  // Redirects to /login if the session is missing or invalid.
  const workspace = await settle(getWorkspace());

  if (!workspace.ok) {
    return (
      <main className="flex min-h-dvh items-center justify-center p-6">
        <Card className="w-full max-w-lg">
          <div className="border-b border-border px-5 py-4">
            <Logo />
          </div>
          <ErrorState title="LedgerLens can't load your workspace" message={workspace.error.message} />
          <p className="px-5 pb-5 text-xs text-muted-foreground">
            See START_HERE.txt → “Start the app”. Reload this page once the API is running.
          </p>
        </Card>
      </main>
    );
  }

  const { user, business, businesses } = workspace.data;
  const alerts = await settle(apiGet<AlertsResponse>(`/businesses/${business.id}/dashboard/alerts`));

  return (
    <div className="flex min-h-dvh">
      <Sidebar
        footer={
          <div className="flex items-center justify-between gap-2">
            <p className="truncate text-xs text-muted-foreground" title={business.name}>
              {business.name}
            </p>
            <Badge tone="info">Demo data</Badge>
          </div>
        }
      />
      <div className="flex min-w-0 flex-1 flex-col">
        <Header businesses={businesses} business={business} user={user} alerts={alerts.ok ? alerts.data : null} />
        <main className="flex-1 px-4 py-6 sm:px-6">{children}</main>
      </div>
    </div>
  );
}
