import Link from "next/link";

import { EmptyState } from "@/components/feedback";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <main className="flex min-h-dvh items-center justify-center p-6">
      <div className="text-center">
        <EmptyState title="Page not found" description="The page you were looking for doesn't exist." />
        <Button asChild size="sm">
          <Link href="/">Back to overview</Link>
        </Button>
      </div>
    </main>
  );
}
