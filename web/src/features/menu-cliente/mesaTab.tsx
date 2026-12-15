import type { MesaCtx, MesaTab } from "../../lib/ui/slots";
import { MenuCliente } from "./MenuCliente";

function Pedir({ sesionId, participanteId }: MesaCtx) {
  return <MenuCliente sesionId={sesionId} participanteId={participanteId} />;
}

/** Digital menu with cart for the customer who does not chat (APY-088). Order 31: right after the read-only "Menú". */
export const mesaTab: MesaTab = { id: "pedir", label: "Pedir", order: 31, Component: Pedir };
