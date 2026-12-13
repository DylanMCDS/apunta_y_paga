import type { ComponentType, ReactNode } from "react";

/**
 * Feature slots (APY-037). A feature adds a file under web/src/features/<name>/ and the hubs render it;
 * later tasks add files, they never edit the hubs. Files discovered with import.meta.glob:
 *   mesaTab.tsx     export const mesaTab: MesaTab         customer table-page tabs
 *   mesaAction.tsx  export const mesaAction: MesaAction   customer buttons under the tabs
 *   tableAction.tsx export const tableAction: TableAction owner table-panel actions
 *   mapaPanel.tsx   export const mapaPanel: MapaPanel     owner panels under the map
 *   nav.ts          export const nav: NavEntry            owner nav entries
 * Every slot has an `order` (default 100; lower first).
 */

export type Ordered = { id: string; order?: number };

export type CobroMesa = { monto_cents: number; estado: string; metodo: string };

/** What the table page knows about the customer, passed to tabs and buttons. */
export type MesaCtx = { sesionId: number | null; participanteId: number | null; total_cents: number; cobro: CobroMesa | null };

export type MesaTab = Ordered & { label: string; Component: ComponentType<MesaCtx> };
export type MesaAction = Ordered & { Component: ComponentType<MesaCtx> };

/** What the owner table panel knows about the selected table. */
export type TableCtx = { sesionId: number; lugarId: number; markerId: number | null; nombre: string };
export type TableAction = Ordered & { label: string; href: (t: TableCtx) => string };
export type MapaPanel = Ordered & { Component: ComponentType<{ mesa: TableCtx | null }> };
export type NavEntry = Ordered & { path: string; label: string; icon: ReactNode };

/** Pure: pick `key` out of every module that exports it, sorted by `order` then path (stable). */
export function collectSlots<T extends Ordered>(modules: Record<string, Record<string, unknown>>, key: string): T[] {
  return Object.entries(modules)
    .filter(([, m]) => m[key] != null)
    .sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))
    .map(([, m]) => m[key] as T)
    .sort((x, y) => (x.order ?? 100) - (y.order ?? 100));
}

type Mods = Record<string, Record<string, unknown>>;

export const mesaTabs = collectSlots<MesaTab>(import.meta.glob("../../features/*/mesaTab.tsx", { eager: true }) as Mods, "mesaTab");
export const mesaActions = collectSlots<MesaAction>(import.meta.glob("../../features/*/mesaAction.tsx", { eager: true }) as Mods, "mesaAction");
export const tableActions = collectSlots<TableAction>(import.meta.glob("../../features/*/tableAction.tsx", { eager: true }) as Mods, "tableAction");
export const mapaPanels = collectSlots<MapaPanel>(import.meta.glob("../../features/*/mapaPanel.tsx", { eager: true }) as Mods, "mapaPanel");
export const navEntries = collectSlots<NavEntry>(import.meta.glob("../../features/*/nav.ts", { eager: true }) as Mods, "nav");
