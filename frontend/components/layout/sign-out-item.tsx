"use client";

import { LogOut } from "lucide-react";
import { useTransition } from "react";

import { logout } from "@/app/login/actions";
import { DropdownMenuItem } from "@/components/ui/dropdown-menu";

/**
 * Calls the sign-out server action directly. (A <form> inside the menu would not work: the
 * menu closes and unmounts the form before the browser submits it.)
 */
export function SignOutItem() {
  const [pending, startTransition] = useTransition();
  return (
    <DropdownMenuItem
      disabled={pending}
      onSelect={() => startTransition(() => logout())}
    >
      <LogOut />
      {pending ? "Signing out…" : "Sign out"}
    </DropdownMenuItem>
  );
}
