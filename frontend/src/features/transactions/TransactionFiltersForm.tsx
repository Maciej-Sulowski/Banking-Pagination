import { type SubmitEvent, useId } from "react";

import { Button } from "@/shared/ui/button";
import { Input } from "@/shared/ui/input";
import { Label } from "@/shared/ui/label";

import { filtersSchema, type TransactionFilters } from "./filters";

interface TransactionFiltersFormProps {
  filters: TransactionFilters;
  onChange: (filters: TransactionFilters) => void;
}

export function TransactionFiltersForm({ filters, onChange }: TransactionFiltersFormProps) {
  const id = useId();

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // An empty field does not pass the schema, which turns it into "no filter".
    onChange(filtersSchema.parse(Object.fromEntries(new FormData(event.currentTarget))));
  }

  return (
    // The fields keep their own state until submitted. The key resets them when the filters
    // change from outside, for example with the browser's Back button.
    <form
      key={JSON.stringify(filters)}
      className="flex flex-wrap items-end gap-4"
      onSubmit={submit}
    >
      <div className="grid gap-2">
        <Label htmlFor={`${id}-direction`}>Direction</Label>
        <select
          id={`${id}-direction`}
          name="direction"
          defaultValue={filters.direction ?? ""}
          className="h-9 rounded-md border border-input bg-background px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50"
        >
          <option value="">All</option>
          <option value="incoming">Incoming</option>
          <option value="outgoing">Outgoing</option>
        </select>
      </div>
      {(["from", "to"] as const).map((name) => (
        <div key={name} className="grid gap-2">
          <Label htmlFor={`${id}-${name}`}>{name === "from" ? "From" : "To"}</Label>
          <Input
            id={`${id}-${name}`}
            name={name}
            type="date"
            min="2000-01-01"
            max="2099-12-31"
            defaultValue={filters[name] ?? ""}
          />
        </div>
      ))}
      <Button type="submit">Apply</Button>
      <Button
        type="button"
        variant="outline"
        onClick={() => {
          onChange({});
        }}
      >
        Clear
      </Button>
    </form>
  );
}
