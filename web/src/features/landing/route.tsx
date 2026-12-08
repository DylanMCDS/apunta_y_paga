import type { FeatureRoute } from "../../lib/ui";
import { Landing } from "./Landing";

// The page a jury opens first. Claims "/" ahead of the Home stand-in in App.tsx.
export const route: FeatureRoute = { path: "/", shell: "guest", Component: Landing };
