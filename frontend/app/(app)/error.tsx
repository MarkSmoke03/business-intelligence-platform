"use client";

import { ErrorState } from "@/components/feedback";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

export default function AppError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <Card className="mx-auto max-w-xl">
      <ErrorState
        title="Something went wrong on this page"
        message={error.message || "An unexpected error occurred."}
        action={
          <Button size="sm" onClick={reset}>
            Try again
          </Button>
        }
      />
    </Card>
  );
}
