import { createFileRoute, redirect, useRouter } from "@tanstack/react-router";
import { z } from "zod";

import { LoginForm } from "@/features/auth/LoginForm";
import { getRedirectTarget } from "@/features/auth/redirect-target";
import { Card, CardContent, CardHeader } from "@/shared/ui/card";

export const Route = createFileRoute("/login")({
  // A malformed value is ignored: it must not keep anyone from signing in.
  validateSearch: z.object({ redirect: z.string().optional().catch(undefined) }),
  beforeLoad: async ({ context: { session }, search }) => {
    // If the API cannot be reached, show the form; submitting it reports the problem.
    const token = await session.getAccessToken().catch(() => undefined);
    if (token !== undefined) {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- the router's own API
      throw redirect({ href: getRedirectTarget(search.redirect), replace: true });
    }
  },
  component: LoginPage,
});

function LoginPage() {
  const router = useRouter();
  const { session } = Route.useRouteContext();

  return (
    <main className="flex min-h-svh items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <h1 className="text-xl font-semibold">Sign in</h1>
        </CardHeader>
        <CardContent>
          <LoginForm
            onSubmit={async (credentials) => {
              await session.login(credentials);
              // Runs beforeLoad again, which now redirects to the requested page.
              await router.invalidate();
            }}
          />
        </CardContent>
      </Card>
    </main>
  );
}
