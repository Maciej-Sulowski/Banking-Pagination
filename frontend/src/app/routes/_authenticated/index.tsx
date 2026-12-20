import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { AccountList } from "@/features/accounts/AccountList";
import { accountsQuery } from "@/features/accounts/api";

export const Route = createFileRoute("/_authenticated/")({
  beforeLoad: ({ context: { user } }) => {
    if (user.role === "staff") {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- the router's own API
      throw redirect({ to: "/customers", replace: true });
    }
  },
  // "static" accepts cached data of any age, and the component then refreshes it.
  loader: ({ context: { queryClient } }) =>
    queryClient.query({ ...accountsQuery, staleTime: "static" }),
  component: HomePage,
});

function HomePage() {
  const { user } = Route.useRouteContext();
  const { data: accounts } = useSuspenseQuery(accountsQuery);

  return (
    <div className="grid gap-6">
      <h1 className="text-2xl font-semibold">Welcome, {user.full_name}</h1>
      <AccountList accounts={accounts} />
    </div>
  );
}
