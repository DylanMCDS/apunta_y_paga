import { Compass } from "@phosphor-icons/react";
import { createElement } from "react";

import type { NavEntry } from "../../lib/ui/slots";

export const nav: NavEntry = { id: "brujula", path: "/brujula", label: "Brújula", icon: createElement(Compass, { size: 20, weight: "bold" }), order: 30 };
