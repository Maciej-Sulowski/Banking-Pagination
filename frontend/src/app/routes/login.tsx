import { createFileRoute } from "@tanstack/react-router";

import { login } from "@/features/auth/api";
import { LoginForm } from "@/features/auth/LoginForm";
import { Card, CardContent, CardHeader } from "@/shared/ui/card";

export const Route = createFileRoute("/login")({
  component: LoginPage,
});

function LoginPage() {
  const navigate = Route.useNavigate();

  return (
    <main className="flex min-h-svh items-center justify-center p-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <h1 className="text-xl font-semibold">Sign in</h1>
        </CardHeader>
        <CardContent>
          <LoginForm
            onSubmit={async (credentials) => {
              await login(credentials);
              await navigate({ to: "/" });
            }}
          />
        </CardContent>
      </Card>
    </main>
  );
}
