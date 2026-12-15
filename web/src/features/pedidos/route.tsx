import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader, PageLayout } from "../../lib/ui/shell";
import { Pedidos } from "./Pedidos";

function PedidosPage() {
  return (
    <PageLayout
      recipe="flow"
      header={<PageHeader title="Pedidos" subtitle="Los que llegan por chat o del mesero, esperando tu respuesta" />}
    >
      <Pedidos negocioId={null} />
    </PageLayout>
  );
}

export const route: FeatureRoute = { path: "/negocio/pedidos", Component: PedidosPage, shell: "owner" };
