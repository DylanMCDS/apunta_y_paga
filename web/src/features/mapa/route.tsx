import type { FeatureRoute } from "../../lib/ui";
import { Mapa } from "./Mapa";

export const route: FeatureRoute = { path: "/negocio", Component: () => <Mapa />, shell: "owner" };
