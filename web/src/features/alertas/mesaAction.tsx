import type { MesaAction } from "../../lib/ui/slots";
import { LlamarMesero } from "./LlamarMesero";

export const mesaAction: MesaAction = { id: "llamar-mesero", order: 80, Component: LlamarMesero };
