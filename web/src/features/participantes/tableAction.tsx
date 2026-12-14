import type { TableAction } from "../../lib/ui/slots";

/** Owner table panel: who is at this table (staff approves after 60 s or removes, /participantes/:sesionId). */
export const tableAction: TableAction = {
  id: "participantes",
  label: "Participantes",
  order: 20,
  href: (t) => `/participantes/${t.sesionId}`,
};
