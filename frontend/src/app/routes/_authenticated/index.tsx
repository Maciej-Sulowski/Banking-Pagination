import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { AccountList } from "@/features/accounts/AccountList";
import { accountsQuery } from "@/features/accounts/api";

export const Route = createFileRoute("/_authenticated/")({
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
