import { Suspense } from "react";

import { BusinessSelect } from "@/components/layout/business-select";
import { DateRangeSelect } from "@/components/layout/date-range-select";
import { MobileNav } from "@/components/layout/mobile-nav";
import { Notifications } from "@/components/layout/notifications";
import { PageTitle } from "@/components/layout/page-title";
import { UserMenu } from "@/components/layout/user-menu";
import type { AlertsResponse, Business, SessionInfo } from "@/types/api";

type HeaderProps = {
  businesses: Business[];
  business: Business;
  session: SessionInfo | null;
  alerts: AlertsResponse | null;
};

export function Header({ businesses, business, session, alerts }: HeaderProps) {
  return (
    <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur supports-[backdrop-filter]:bg-surface/80">
      <div className="flex h-14 items-center gap-3 px-4 sm:px-6">
        <MobileNav businessName={business.name} />
        <PageTitle />
        <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
          <div className="hidden md:block">
            <BusinessSelect
              businesses={businesses.map(({ id, name, city }) => ({ id, name, city }))}
              activeId={business.id}
            />
          </div>
          <Suspense fallback={null}>
            <DateRangeSelect />
          </Suspense>
          <Notifications alerts={alerts} />
          <UserMenu session={session} />
        </div>
      </div>
    </header>
  );
}
