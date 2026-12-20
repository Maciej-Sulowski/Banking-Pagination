import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "@tanstack/react-router";
import { useEffect } from "react";

import { Button } from "@/shared/ui/button";

import { customersQuery } from "./api";
import { CustomersFilterForm } from "./CustomersFilterForm";
import { CustomersTable } from "./CustomersTable";
import { Pagination } from "./Pagination";
import type { CustomersSearch } from "./search";

export function CustomersPage({ search }: { search: CustomersSearch }) {
  const navigate = useNavigate({ from: "/customers" });

  return (
    <div className="grid gap-6">
      <h1 className="text-2xl font-semibold">Customers</h1>
      <CustomersFilterForm
        filters={{ search: search.search, status: search.status }}
        onChange={(filters) => {
          void navigate({ to: ".", search: { ...search, ...filters, page: 1 } });
        }}
      />
      <CustomersResults search={search} />
    </div>
  );
}

function CustomersResults({ search }: { search: CustomersSearch }) {
  const navigate = useNavigate({ from: "/customers" });
  const queryClient = useQueryClient();
  const { data, error, isFetching, isPlaceholderData, refetch } = useQuery(customersQuery(search));

  const pageCount = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;
  const isCurrent = data !== undefined && !isPlaceholderData;

  useEffect(() => {
    if (data && isCurrent && data.page < pageCount) {
      // If it fails, opening that page reports the error.
      queryClient.query(customersQuery({ ...search, page: data.page + 1 })).catch(() => null);
    }
  }, [data, isCurrent, pageCount, queryClient, search]);

  useEffect(() => {
    // The last page may be gone: its only customer was deactivated, or the link is old.
    if (isCurrent && search.page > pageCount) {
      void navigate({ to: ".", search: { ...search, page: pageCount }, replace: true });
    }
  }, [isCurrent, pageCount, navigate, search]);

  if (!data) {
    return error ? (
      <div role="alert" className="flex items-center gap-4">
        <p>Loading customers failed.</p>
        <Button variant="outline" size="sm" disabled={isFetching} onClick={() => void refetch()}>
          Try again
        </Button>
      </div>
    ) : (
      <p role="status" className="text-muted-foreground">
        Loading…
      </p>
    );
  }
  if (data.total === 0) {
    return <p className="text-muted-foreground">No customers found.</p>;
  }

  const firstRow = (data.page - 1) * data.page_size + 1;
  return (
    <div className="grid gap-4">
      <CustomersTable
        customers={data.items}
        sort={search.sort}
        order={search.order}
        isLoading={isPlaceholderData}
      />
      <div className="flex flex-wrap items-center justify-between gap-4">
        <p role="status" className="text-sm text-muted-foreground">
          {firstRow}–{firstRow + data.items.length - 1} of {data.total} customers
        </p>
        <Pagination page={search.page} pageCount={pageCount} />
      </div>
    </div>
  );
}
