import type { MapaPanel } from "../../lib/ui/slots";
import { Pedidos } from "./Pedidos";

/** Owner map: pending orders under the map, live. */
export const mapaPanel: MapaPanel = {
  id: "pedidos-pendientes",
  order: 20,
  Component: () => <Pedidos negocioId={null} />,
};
