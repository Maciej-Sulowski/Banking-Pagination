import { useRouter } from "@tanstack/react-router";

import { Button } from "@/shared/ui/button";

/** Shown when a route fails to load or render. Hides the error itself from the user. */
export function ErrorPage() {
  const router = useRouter();

  return (
    <main
      className="mx-auto flex max-w-md flex-col items-center gap-4 p-8 text-center"
      role="alert"
    >
      <h1 className="text-2xl font-semibold">Something went wrong</h1>
      <p className="text-muted-foreground">Please try again in a moment.</p>
      <Button onClick={() => void router.invalidate()}>Try again</Button>
    </main>
  );
}
