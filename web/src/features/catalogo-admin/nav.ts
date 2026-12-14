import { ForkKnife } from "@phosphor-icons/react";
import { createElement } from "react";

import type { NavEntry } from "../../lib/ui/slots";

export const nav: NavEntry = { id: "catalogo", path: "/negocio/catalogo", label: "Catálogo", icon: createElement(ForkKnife, { size: 20, weight: "bold" }), order: 40 };
