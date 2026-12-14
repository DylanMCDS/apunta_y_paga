import type { FeatureRoute } from "../../lib/ui";
import { Entrar } from "./Entrar";
import { installUnauthorizedRedirect } from "./session";

installUnauthorizedRedirect();

export const route: FeatureRoute = { path: "/entrar", Component: () => <Entrar />, shell: "none" };
