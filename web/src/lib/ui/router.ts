import type { ComponentType } from "react";

/**
 * Feature route contract (APY-003). A feature adds `web/src/features/<name>/route.tsx` exporting
 *   export const route: FeatureRoute = { path: "/negocio", Component: Mapa, shell: "owner" };
 * App.tsx discovers it; nobody else edits App.tsx.
 * - path: "/negocio", "/l/:token" (":name" segments become params)
 * - shell: "owner" (top nav + bottom bar), "guest" (brand bar only, customer pages), "none" (landing draws its own)
 */
export type FeatureRoute = {
  path: string;
  Component: ComponentType<{ params: Record<string, string> }>;
  shell?: "owner" | "guest" | "none";
};

export function matchPath(pattern: string, pathname: string): Record<string, string> | null {
  const p = pattern.split("/").filter(Boolean);
  const s = pathname.split("/").filter(Boolean);
  if (p.length !== s.length) return null;
  const params: Record<string, string> = {};
  for (let i = 0; i < p.length; i++) {
    if (p[i].startsWith(":")) {
      const v = safeDecode(s[i]);
      if (v === null) return null; // malformed escape ("/l/%"): no match, never a URIError
      params[p[i].slice(1)] = v;
    }
    else if (p[i] !== s[i]) return null;
  }
  return params;
}

function safeDecode(seg: string): string | null {
  try {
    return decodeURIComponent(seg);
  } catch {
    return null;
  }
}
