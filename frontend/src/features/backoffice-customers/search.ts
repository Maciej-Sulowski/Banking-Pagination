import { z } from "zod";

/** State of the customers table as it appears in the URL. Malformed values are ignored. */
export const customersSearchSchema = z.object({
  page: z.int().min(1).max(10_000).default(1).catch(1),
  sort: z.enum(["full_name", "email", "created_at"]).default("full_name").catch("full_name"),
  order: z.enum(["asc", "desc"]).default("asc").catch("asc"),
  status: z.enum(["active", "inactive", "all"]).default("active").catch("active"),
  search: z
    // The router reads "?search=123" as a number.
    .union([z.string(), z.number().transform(String)])
    .pipe(z.string().trim().max(100))
    .default("")
    .catch(""),
});

export type CustomersSearch = z.output<typeof customersSearchSchema>;

/** Left out of the URL, so that it shows only what was changed. */
export const CUSTOMERS_SEARCH_DEFAULTS: CustomersSearch = customersSearchSchema.parse({});
