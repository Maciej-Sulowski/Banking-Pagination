import { createFileRoute } from "@tanstack/react-router";

export const Route = createFileRoute("/_authenticated/")({
  component: HomePage,
});

function HomePage() {
  const { user } = Route.useRouteContext();

  return <h1 className="text-2xl font-semibold">Welcome, {user.full_name}</h1>;
}
