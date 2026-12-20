// One fixed locale, because the interface is in English only.
const LOCALE = "en-GB";

/** Format an amount from the API. It stays a string, so no precision is lost on the way. */
export function formatMoney(amount: string, currency: string) {
  return new Intl.NumberFormat(LOCALE, { style: "currency", currency }).format(
    amount as Intl.StringNumericLiteral,
  );
}

/** Split an IBAN into groups of four characters, as printed on paper. */
export function formatIban(iban: string) {
  return iban.replace(/(.{4})(?=.)/g, "$1 ");
}
