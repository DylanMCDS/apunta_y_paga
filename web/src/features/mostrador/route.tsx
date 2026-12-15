import { PageHeader, PageLayout, type FeatureRoute } from "../../lib/ui";
import { Mostrador } from "./Mostrador";

const NegocioMostrador: FeatureRoute["Component"] = () => (
  <PageLayout recipe="detail" header={<PageHeader title="Mostrador" subtitle="Fila en vivo y código del día" />}>
    <Mostrador negocioId={1} />
  </PageLayout>
);

export const route: FeatureRoute = { path: "/negocio/mostrador", shell: "owner", Component: NegocioMostrador };
