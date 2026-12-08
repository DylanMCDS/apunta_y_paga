import type { FeatureRoute } from "../../lib/ui";
import { Cuenta } from "./Cuenta";

export const route: FeatureRoute = {
  path: "/cuenta/:sesion",
  Component: ({ params }) => <Cuenta sesionId={params.sesion} />,
  shell: "guest",
};
