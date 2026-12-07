// Money is cents on the wire; the UI shows "$184.00" (es-MX, tabular mono via the .tnum class).
const fmt = new Intl.NumberFormat("es-MX", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export function pesos(cents: number): string {
  return `$${fmt.format(cents / 100)}`;
}
