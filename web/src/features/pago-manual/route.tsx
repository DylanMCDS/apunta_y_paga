import type { FeatureRoute } from "../../lib/ui";
import { PagoManual } from "./PagoManual";

// /pago-manual/:sesion — staff marks who paid cash or on their own terminal (opened from the table panel).
export const route: FeatureRoute = { path: "/pago-manual/:sesion", Component: ({ params }) => <PagoManual sesionId={params.sesion} />, shell: "owner" };
