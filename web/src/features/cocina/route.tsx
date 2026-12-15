import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader } from "../../lib/ui/shell";
import { Cocina } from "./Cocina";

function CocinaPage() {
  return (
    <div className="mx-auto flex max-w-[1200px] flex-col gap-6 px-4 py-6 md:px-6">
      <PageHeader title="Cocina" subtitle="Comandas en orden de llegada: márcalas listas al salir" />
      <Cocina negocioId={null} />
    </div>
  );
}

export const route: FeatureRoute = { path: "/negocio/cocina", Component: CocinaPage, shell: "owner" };
