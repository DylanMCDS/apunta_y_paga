import type { TableAction } from "../../lib/ui/slots";

/** Owner table panel: take an order for this table's session (APY-009 waiter screen). */
export const tableAction: TableAction = {
  id: "tomar-pedido",
  label: "Tomar pedido",
  order: 10,
  href: (t) => `/mesero/${t.sesionId}`,
};
