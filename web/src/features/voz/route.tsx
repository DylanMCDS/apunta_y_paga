import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader, PageLayout } from "../../lib/ui/shell";
import { Voz } from "./Voz";

function VozPage() {
  const params = new URLSearchParams(window.location.search);
  const sesionId = Number(params.get("sesion"));
  const mesa = params.get("mesa") ?? "Mesa";
  return (
    <PageLayout
      recipe="flow"
      header={<PageHeader title="Apuntar con voz" subtitle="Mantén el botón, dicta y confirma el borrador" />}
    >
      {Number.isInteger(sesionId) && sesionId > 0 ? (
        <Voz sesionId={sesionId} mesaNombre={mesa} />
      ) : (
        <p className="text-text-2">Abre esta pantalla desde una mesa para dictar su pedido.</p>
      )}
    </PageLayout>
  );
}

export const route: FeatureRoute = { path: "/negocio/voz", Component: VozPage, shell: "owner" };
