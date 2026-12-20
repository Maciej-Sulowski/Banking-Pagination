import { Link } from "@tanstack/react-router";

import { formatDate } from "@/shared/lib/format";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/shared/ui/table";

import type { Customer } from "./api";
import { DeactivateCustomerButton } from "./DeactivateCustomerButton";
import type { CustomersSearch } from "./search";

const COLUMNS = [
  { sort: "full_name", label: "Name" },
  { sort: "email", label: "Email" },
  { sort: "created_at", label: "Customer since" },
] as const;

interface CustomersTableProps {
  customers: Customer[];
  sort: CustomersSearch["sort"];
  order: CustomersSearch["order"];
  /** The rows belong to the previous page, and the requested one is still loading. */
  isLoading: boolean;
}

export function CustomersTable({ customers, sort, order, isLoading }: CustomersTableProps) {
  return (
    <Table aria-label="Customers" aria-busy={isLoading} className={isLoading ? "opacity-50" : ""}>
      <TableHeader>
        <TableRow>
          {COLUMNS.map((column) => {
            const isSorted = column.sort === sort;
            const isAscending = isSorted && order === "asc";
            return (
              <TableHead
                key={column.sort}
                aria-sort={isSorted ? (isAscending ? "ascending" : "descending") : undefined}
              >
                <Link
                  from="/customers"
                  to="."
                  // A new order makes the current page number meaningless.
                  search={(previous) => ({
                    ...previous,
                    page: 1,
                    sort: column.sort,
                    order: isAscending ? "desc" : "asc",
                  })}
                  className="hover:underline"
                >
                  {column.label}
                  <span aria-hidden="true">{isSorted && (isAscending ? " ↑" : " ↓")}</span>
                </Link>
              </TableHead>
            );
          })}
          <TableHead>Status</TableHead>
          <TableHead>
            <span className="sr-only">Actions</span>
          </TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {customers.map((customer) => (
          <TableRow key={customer.id}>
            <TableCell className="font-medium">{customer.full_name}</TableCell>
            <TableCell>{customer.email}</TableCell>
            <TableCell>{formatDate(customer.created_at)}</TableCell>
            <TableCell>{customer.is_active ? "Active" : "Inactive"}</TableCell>
            <TableCell className="text-right">
              {customer.is_active && <DeactivateCustomerButton customer={customer} />}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  );
}
