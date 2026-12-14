import type { FeatureRoute } from "../../lib/ui";
import { MesaAcciones } from "./MesaAcciones";

// /acciones/:sesion — owner actions for one table (opened from the table panel).
export const route: FeatureRoute = { path: "/acciones/:sesion", Component: ({ params }) => <MesaAcciones sesionId={params.sesion} />, shell: "owner" };
