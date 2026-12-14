import type { FeatureRoute } from "../../lib/ui";
import { CatalogoAdmin } from "./CatalogoAdmin";

export const route: FeatureRoute = { path: "/negocio/catalogo", Component: () => <CatalogoAdmin />, shell: "owner" };
