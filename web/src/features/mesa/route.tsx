import type { FeatureRoute } from "../../lib/ui";
import { MesaPage } from "./MesaPage";

export const route: FeatureRoute = { path: "/l/:token", Component: MesaPage, shell: "guest" };
