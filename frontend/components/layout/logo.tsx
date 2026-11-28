import { cn } from "@/lib/utils";

/** LedgerLens mark: ledger lines viewed through a lens. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={cn("size-6", className)} aria-hidden="true">
      <rect width="24" height="24" rx="6" fill="var(--primary)" />
      <rect x="5" y="7" width="9" height="1.8" rx="0.9" fill="#fff" opacity="0.55" />
      <rect x="5" y="11.1" width="6" height="1.8" rx="0.9" fill="#fff" opacity="0.55" />
      <rect x="5" y="15.2" width="7.5" height="1.8" rx="0.9" fill="#fff" opacity="0.55" />
      <circle cx="15.5" cy="12.5" r="3.6" fill="none" stroke="#fff" strokeWidth="1.8" />
      <path d="M18.2 15.2 20 17" stroke="#fff" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

export function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <span className="text-[15px] font-semibold tracking-tight text-foreground">LedgerLens</span>
    </div>
  );
}
