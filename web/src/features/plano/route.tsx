import type { FeatureRoute } from "../../lib/ui";
import { Plano } from "./Plano";

export const route: FeatureRoute = { path: "/negocio/plano", Component: () => <Plano />, shell: "owner" };
