import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader, PageLayout } from "../../lib/ui/shell";
import { Cocina } from "./Cocina";

function CocinaPage() {
  return (
    <PageLayout
      recipe="detail"
      header={<PageHeader title="Cocina" subtitle="Comandas en orden de llegada: márcalas listas al salir" />}
    >
      <Cocina negocioId={null} />
    </PageLayout>
  );
}

export const route: FeatureRoute = { path: "/negocio/cocina", Component: CocinaPage, shell: "owner" };
