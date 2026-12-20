import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, Link, notFound } from "@tanstack/react-router";

import { accountsQuery } from "@/features/accounts/api";
import { transactionsQuery } from "@/features/transactions/api";
import { filtersSchema } from "@/features/transactions/filters";
import { TransactionFiltersForm } from "@/features/transactions/TransactionFiltersForm";
import { TransactionHistory } from "@/features/transactions/TransactionHistory";
import { formatIban, formatMoney } from "@/shared/lib/format";

export const Route = createFileRoute("/_authenticated/accounts/$accountId")({
  validateSearch: filtersSchema,
  loaderDeps: ({ search }) => search,
  loader: async ({ context: { queryClient }, params: { accountId }, deps: filters }) => {
    const accounts = await queryClient.query({ ...accountsQuery, staleTime: "static" });
    if (!accounts.some((account) => account.id === accountId)) {
      // eslint-disable-next-line @typescript-eslint/only-throw-error -- the router's own API
      throw notFound();
    }
    await queryClient.infiniteQuery({
      ...transactionsQuery(accountId, filters),
      staleTime: "static",
    });
  },
  component: AccountPage,
});

function AccountPage() {
  const { accountId } = Route.useParams();
  const filters = Route.useSearch();
  const navigate = Route.useNavigate();
  const { data: accounts } = useSuspenseQuery(accountsQuery);
  const account = accounts.find(({ id }) => id === accountId);

  // The loader has checked it, but a refresh in the background may remove the account.
  if (!account) {
    return <p>This account is no longer available.</p>;
  }

  return (
    <div className="grid gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div className="grid gap-1">
          <Link to="/" className="text-sm text-primary underline-offset-4 hover:underline">
            All accounts
          </Link>
          <h1 className="text-2xl font-semibold">{account.name}</h1>
          <p className="text-sm text-muted-foreground">{formatIban(account.iban)}</p>
        </div>
        <p className="text-2xl font-semibold tabular-nums">
          {formatMoney(account.balance, account.currency)}
        </p>
      </div>
      <TransactionFiltersForm filters={filters} onChange={(search) => void navigate({ search })} />
      <div>
        <TransactionHistory accountId={accountId} currency={account.currency} filters={filters} />
      </div>
    </div>
  );
}
