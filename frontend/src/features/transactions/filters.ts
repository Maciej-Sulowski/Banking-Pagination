import { z } from "zod";

// Limits the year too: while a date is being typed, browsers report years such as 0002.
const dateSchema = z.iso
  .date()
  .regex(/^20/)
  .optional()
  // A malformed value in the URL is ignored instead of breaking the page.
  .catch(undefined);

/** Filters as they appear in the URL. Dates are calendar days in the user's time zone. */
export const filtersSchema = z.object({
  direction: z.enum(["incoming", "outgoing"]).optional().catch(undefined),
  from: dateSchema,
  to: dateSchema,
});

export type TransactionFilters = z.infer<typeof filtersSchema>;

/** Return the moment a day starts in the user's time zone, `offset` days later. */
function startOfDay(date: string, offset = 0) {
  // A date with a time but no zone is read as local time; a date alone would be UTC.
  const day = new Date(`${date}T00:00:00`);
  // Not 24 hours later: a day lasts 23 or 25 hours when the clocks change.
  day.setDate(day.getDate() + offset);
  return day.toISOString();
}

/** Translate the filters into parameters of the API, which works with exact moments. */
export function toApiParams({ direction, from, to }: TransactionFilters) {
  return {
    ...(direction && { direction }),
    ...(from && { booked_from: startOfDay(from) }),
    // The last day is included, so the range ends where the next day starts.
    ...(to && { booked_before: startOfDay(to, 1) }),
  };
}
