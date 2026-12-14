import type { TableAction } from "../../lib/ui/slots";

export const tableAction: TableAction = { id: "acciones-mesa", label: "Liberar, mover o disputa", order: 70, href: (t) => `/acciones/${t.sesionId}` };
