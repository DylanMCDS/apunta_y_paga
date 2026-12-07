import { useEffect, useState, type ComponentType } from "react";

import { api } from "./lib/api";
import { AppShell, Button, Chip, PageHeader, PageLayout, Surface, matchPath, type FeatureRoute } from "./lib/ui";
import { CobrarLocked, MapaLocked, MesaLocked } from "./lib/ui/locked/LockedScreens";

// Features register themselves: web/src/features/<name>/route.tsx exports `route` (see lib/ui/router.ts).
const discovered: FeatureRoute[] = Object.values(
  import.meta.glob<{ route: FeatureRoute }>("./features/*/route.tsx", { eager: true }),
).map((m) => m.route);

const asRoute = (C: ComponentType) => (() => <C />) as FeatureRoute["Component"];

// Locked reference screens (design lock). They also stand in at the real paths until the feature lands.
const locked: FeatureRoute[] = [
  { path: "/design-lock/mapa", Component: asRoute(MapaLocked), shell: "owner" },
  { path: "/design-lock/cobrar", Component: asRoute(CobrarLocked), shell: "owner" },
  { path: "/design-lock/mesa", Component: asRoute(MesaLocked), shell: "guest" },
  { path: "/negocio", Component: asRoute(MapaLocked), shell: "owner" },
  { path: "/cobrar", Component: asRoute(CobrarLocked), shell: "owner" },
  { path: "/l/:token", Component: asRoute(MesaLocked), shell: "guest" },
];

function Home() {
  const [status, setStatus] = useState<string>("comprobando…");
  useEffect(() => {
    api<{ status: string }>("/health")
      .then((body) => setStatus(body.status))
      .catch(() => setStatus("sin conexión"));
  }, []);
  return (
    <PageLayout recipe="flow" header={<PageHeader title="Apunta y Cobra" subtitle="Apunta tu celular a la mesa. Cobra." />}>
      <Surface>
        <p className="text-text-2">
          Servidor:{" "}
          <Chip tone={status === "ok" ? "ok" : "neutral"} size="sm">
            <span data-testid="health">{status}</span>
          </Chip>
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <Button variant="primary" onClick={() => location.assign("/negocio")}>
            Abrir el mapa
          </Button>
          <Button onClick={() => location.assign("/cobrar")}>Cobrar</Button>
        </div>
      </Surface>
    </PageLayout>
  );
}

const home: FeatureRoute = { path: "/", Component: asRoute(Home), shell: "owner" };

export function resolve(pathname: string): { route: FeatureRoute; params: Record<string, string> } {
  // features first, so a real feature replaces its locked stand-in
  for (const route of [...discovered, ...locked, home]) {
    const params = matchPath(route.path, pathname);
    if (params) return { route, params };
  }
  return { route: home, params: {} };
}

export default function App() {
  const pathname = typeof location === "undefined" ? "/" : location.pathname;
  const { route, params } = resolve(pathname);
  const page = <route.Component params={params} />;
  if (route.shell === "none") return page;
  return (
    <AppShell current={pathname} items={route.shell === "guest" ? [] : undefined}>
      {page}
    </AppShell>
  );
}
