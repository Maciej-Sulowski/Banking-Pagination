import { type SubmitEvent, useId } from "react";

import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";
import { NativeSelect } from "@/shared/ui/native-select";

import { type CustomersSearch, customersSearchSchema } from "./search";

type Filters = Pick<CustomersSearch, "search" | "status">;

interface CustomersFilterFormProps {
  filters: Filters;
  onChange: (filters: Filters) => void;
}

export function CustomersFilterForm({ filters, onChange }: CustomersFilterFormProps) {
  const id = useId();

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const { search, status } = customersSearchSchema.parse(
      Object.fromEntries(new FormData(event.currentTarget)),
    );
    onChange({ search, status });
  }

  return (
    // The key resets the fields when the filters change from outside, for example with the
    // browser's Back button.
    <form
      key={JSON.stringify(filters)}
      role="search"
      className="flex flex-wrap items-end gap-4"
      onSubmit={submit}
    >
      <div className="grid gap-2">
        <Label htmlFor={`${id}-search`}>Name or email</Label>
        <Input
          id={`${id}-search`}
          name="search"
          type="search"
          maxLength={100}
          defaultValue={filters.search}
        />
      </div>
      <div className="grid gap-2">
        <Label htmlFor={`${id}-status`}>Status</Label>
        <NativeSelect id={`${id}-status`} name="status" defaultValue={filters.status}>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
          <option value="all">All</option>
        </NativeSelect>
      </div>
      <Button type="submit">Search</Button>
    </form>
  );
}
