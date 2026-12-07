import { useState } from "react";

import { ChargeCard } from "../ChargeCard";
import { Button, Chip, DemoBadge, Legend, SectionHeader, Stat, Surface } from "../kit";
import { pesos } from "../money";
import { PageHeader, PageLayout } from "../shell";
import { ESTADO_LABEL, ESTADO_VAR, VenueMap, type EstadoMesa } from "../VenueMap";
import { CUENTA, LINEAS, MESAS, PARTES } from "./demo";

// The three locked reference screens (DESIGN.md "Screens"). Later screens copy the one with their recipe.
// They render demo data only; the real features live in web/src/features/<name>/ (other tasks).

const LEGEND = (Object.keys(ESTADO_LABEL) as EstadoMesa[]).map((e) => ({ label: ESTADO_LABEL[e], colorVar: ESTADO_VAR[e] }));

/** Locked 1 · owner map (recipe: map + panel). Hero: the isometric floor with 6 tables by state. */
export function MapaLocked() {
  const [sel, setSel] = useState<number | null>(4);
  const mesa = MESAS.find((m) => m.lugar_id === sel);
  return (
    <PageLayout
      recipe="map"
      header={
        <PageHeader
          title="El Fogón"
          subtitle="Sábado · 6 mesas · en vivo"
          actions={<DemoBadge />}
        />
      }
      stage={
        <div className="rounded-[var(--radius-lg)] border border-line bg-sunken p-2 md:p-4">
          <VenueMap mesas={MESAS} seleccion={sel} onSelect={setSel} />
          <div className="px-2 pt-2">
            <Legend items={LEGEND} size="sm" />
          </div>
        </div>
      }
      panel={
        <>
          <div className="grid grid-cols-3 gap-4 rounded-[var(--radius-lg)] border border-line bg-surface p-4">
            <Stat size="sm" label="Mesas abiertas" value="4" />
            <Stat size="sm" label="Por cobrar" value={pesos(38640)} />
            <Stat size="sm" label="Cobrado hoy" value={pesos(126500)} tone="ok" />
          </div>
          {mesa?.estado === "cuenta" ? (
            <ChargeCard mesa={mesa.nombre} partes={PARTES} total_cents={CUENTA.total_cents} nota="Pidió la cuenta · dividida entre 2 · propina 10%" />
          ) : (
            <Surface size="sm">
              <SectionHeader title={mesa?.nombre ?? "Elige una mesa"} size="sm" aside={mesa && <Chip size="sm">{ESTADO_LABEL[mesa.estado]}</Chip>} />
              <p className="mt-2 text-sm text-text-2">Toca una mesa del mapa para ver su cuenta y cobrar.</p>
            </Surface>
          )}
        </>
      }
    />
  );
}

/** Locked 2 · Cobrar camera (recipe: map + panel, the camera is the stage). Hero: the viewfinder with the "Mesa 4" box. */
export function CobrarLocked() {
  return (
    <PageLayout
      recipe="map"
      header={<PageHeader title="Cobrar" subtitle="Apunta la cámara al letrero de la mesa" actions={<DemoBadge />} />}
      stage={
        <div
          className="relative aspect-square overflow-hidden rounded-[var(--radius-lg)] border border-line md:aspect-[4/3]"
          style={{ background: "var(--sunken)", maxHeight: "calc(100svh - 200px)" }}
          aria-label="Visor de la cámara (vista de referencia)"
        >
          {/* dim still frame of the venue: floor, back wall, other tables out of focus */}
          <div className="absolute inset-x-0 bottom-0 h-[42%]" style={{ background: "var(--floor)" }} />
          <div className="absolute inset-x-0 top-[50%] h-px" style={{ background: "var(--line)" }} />
          <div className="absolute left-[6%] top-[44%] h-[12%] w-[20%] rounded-[var(--radius-sm)] opacity-60" style={{ background: "var(--wall)" }} />
          <div className="absolute right-[6%] top-[42%] h-[14%] w-[22%] rounded-[var(--radius-sm)] opacity-60" style={{ background: "var(--wall)" }} />
          <div className="absolute left-1/2 top-[56%] h-[24%] w-[56%] -translate-x-1/2 rounded-[var(--radius-md)]" style={{ background: "var(--wall)" }} />
          {/* the detected sign, framed by the overlay; sizes follow the stage */}
          <div className="absolute left-1/2 top-[50%] w-[30%] -translate-x-1/2 -translate-y-1/2 rounded-[var(--radius-md)] border-[3px] border-accent p-[4%]">
            <div className="grid place-items-center gap-1 rounded-[var(--radius-sm)] bg-surface p-[10%] shadow-card">
              <svg className="h-auto w-full" viewBox="0 0 6 6" shapeRendering="crispEdges" aria-hidden>
                <rect width="6" height="6" fill="var(--text)" />
                {[
                  [1, 1], [3, 1], [4, 1], [2, 2], [1, 3], [2, 3], [4, 3], [3, 4], [4, 4],
                ].map(([x, y]) => (
                  <rect key={`${x}${y}`} x={x} y={y} width="1" height="1" fill="var(--surface)" />
                ))}
              </svg>
              <span className="text-xs font-semibold">Mesa 4</span>
            </div>
          </div>
          <div className="absolute inset-x-0 top-4 flex justify-center">
            <Chip tone="accent">Mesa 4 · detectada</Chip>
          </div>
          <div className="absolute inset-x-4 bottom-4 flex items-center justify-between">
            <Chip size="sm">Marcador 4 · 3.2 m</Chip>
            <Button size="sm" variant="secondary">
              Elegir en el mapa
            </Button>
          </div>
        </div>
      }
      panel={<ChargeCard mesa="Mesa 4" partes={PARTES} total_cents={CUENTA.total_cents} nota="Dividida entre 2 · propina 10%" />}
    />
  );
}

/** Locked 3 · customer table page /l/:token (recipe: detail). Hero: the live bill total. */
export function MesaLocked() {
  return (
    <PageLayout
      recipe="detail"
      header={
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="text-sm text-text-2">El Fogón</p>
            <h1 className="text-xl font-semibold leading-tight">Mesa 4</h1>
          </div>
          <DemoBadge />
        </div>
      }
    >
      <Surface>
        <div className="flex items-end justify-between gap-3">
          <Stat label="Tu cuenta, en vivo" value={pesos(CUENTA.subtotal_cents)} />
          <Chip tone="accent" size="sm">
            Ana y Luis
          </Chip>
        </div>
        <ul className="mt-5 divide-y divide-line border-y border-line">
          {LINEAS.map((l) => (
            <li key={l.nombre} className="flex items-baseline justify-between gap-3 py-3">
              <span>
                <span className="tnum mr-2 text-text-2">{l.cantidad}×</span>
                {l.nombre}
              </span>
              <span className="tnum">{pesos(l.subtotal_cents)}</span>
            </li>
          ))}
        </ul>
        <p className="mt-3 text-xs text-text-2">Precios congelados al pedir.</p>
      </Surface>

      <Surface>
        <SectionHeader title="Pedir la cuenta" />
        <div className="mt-4 flex flex-col gap-4">
          <fieldset>
            <legend className="mb-2 text-sm text-text-2">Propina</legend>
            <div className="grid grid-cols-4 gap-2">
              {[0, 10, 15, 20].map((p) => (
                <Button key={p} size="sm" variant="secondary" aria-pressed={p === CUENTA.propina_pct} className={p === CUENTA.propina_pct ? "border-text" : undefined}>
                  {p}%
                </Button>
              ))}
            </div>
          </fieldset>
          <fieldset>
            <legend className="mb-2 text-sm text-text-2">Dividir</legend>
            <div className="grid grid-cols-2 gap-2">
              <Button size="sm" variant="secondary">
                Uno paga todo
              </Button>
              <Button size="sm" variant="secondary" aria-pressed className="border-text">
                Entre 2 · {pesos(10120)}
              </Button>
            </div>
          </fieldset>
          <div className="flex items-baseline justify-between border-t border-line pt-4">
            <span className="text-text-2">Total con propina</span>
            <span className="tnum text-lg font-semibold">{pesos(CUENTA.total_cents)}</span>
          </div>
          <Button variant="primary" className="w-full">
            Pedir la cuenta
          </Button>
          <p className="text-center text-xs text-text-2">El cobro llega a la app de tu banco por CoDi. No necesitas instalar nada.</p>
        </div>
      </Surface>
    </PageLayout>
  );
}
