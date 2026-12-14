import type { TableAction } from "../../lib/ui/slots";

export const tableAction: TableAction = { id: "pago-manual", label: "Pagó en efectivo / terminal", order: 60, href: (t) => `/pago-manual/${t.sesionId}` };
