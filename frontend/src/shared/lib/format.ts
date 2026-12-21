// One fixed locale, because the interface is in English only.
const LOCALE = "en-GB";

// Creating a formatter is slow compared to using it, and lists format hundreds of values.
const moneyFormats = new Map<string, Intl.NumberFormat>();
const dateFormat = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium" });
const dateTimeFormat = new Intl.DateTimeFormat(LOCALE, { dateStyle: "medium", timeStyle: "short" });

/** Format an amount from the API. It stays a string, so no precision is lost on the way. */
export function formatMoney(amount: string, currency: string) {
  let format = moneyFormats.get(currency);
  if (!format) {
    format = new Intl.NumberFormat(LOCALE, { style: "currency", currency });
    moneyFormats.set(currency, format);
  }
  return format.format(amount as Intl.StringNumericLiteral);
}

/** Format the day of a moment from the API in the user's time zone. */
export function formatDate(isoDate: string) {
  return dateFormat.format(new Date(isoDate));
}

/** Format a moment from the API in the user's time zone. */
export function formatDateTime(isoDate: string) {
  return dateTimeFormat.format(new Date(isoDate));
}

/** Split an IBAN into groups of four characters, as printed on paper. */
export function formatIban(iban: string) {
  return iban.replace(/(.{4})(?=.)/g, "$1 ");
}
