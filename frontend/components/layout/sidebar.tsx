import { Logo } from "@/components/layout/logo";
import { SidebarNav } from "@/components/layout/sidebar-nav";

export function Sidebar({ footer }: { footer?: React.ReactNode }) {
  return (
    <aside className="sticky top-0 hidden h-dvh w-60 shrink-0 flex-col border-r border-border bg-surface lg:flex">
      <div className="flex h-14 items-center border-b border-border px-5">
        <Logo />
      </div>
      <SidebarNav />
      {footer ? <div className="border-t border-border px-5 py-3">{footer}</div> : null}
    </aside>
  );
}
