import type { FeatureRoute } from "../../lib/ui";
import { Cobrar } from "./Cobrar";

export const route: FeatureRoute = { path: "/cobrar", shell: "owner", Component: Cobrar };
