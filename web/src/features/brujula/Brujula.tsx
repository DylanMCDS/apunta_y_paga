import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, DemoBadge, ESTADO_LABEL, ESTADO_VAR, Legend, PageHeader, PageLayout, SectionHeader, Surface, VenueMap, type EstadoMesa, type MesaEnMapa } from "../../lib/ui";
import type { MesaApi } from "../mapa/Mapa";
import { HeadingSmoother, headingFromEvent, pickCandidates, requestHeadingPermission, type MesaPos } from "./compass";

// Owner compass (APY-043). Recipe: map + panel. Hero: the floor plan with the table in the phone's direction lit.

type MapaApi = { negocio_id: number; mesas: MesaApi[] };
type OrientationEvent = { webkitCompassHeading?: number; alpha?: number | null; absolute?: boolean };

const LEGEND = (Object.keys(ESTADO_LABEL) as EstadoMesa[]).map((e) => ({ label: ESTADO_LABEL[e], colorVar: ESTADO_VAR[e] }));

export function Brujula() {
  const [mesas, setMesas] = useState<MesaApi[]>([]);
  const [error, setError] = useState(false);
  const [heading, setHeading] = useState<number | null>(null);
  const [estado, setEstado] = useState<"idle" | "activa" | "denegada">("idle");
  const [offset, setOffset] = useState(0);
  const smoother = useRef(new HeadingSmoother(200));
  const seguro = typeof window === "undefined" ? true : window.isSecureContext;

  useEffect(() => {
    api<MapaApi>("/negocio/mapa")
      .then((b) => setMesas(b.mesas))
      .catch(() => setError(true));
  }, []);

  const onOrientation = useCallback((e: Event) => {
    const h = headingFromEvent(e as unknown as OrientationEvent);
    if (h !== null) setHeading(smoother.current.push(h, performance.now()));
  }, []);

  useEffect(() => {
    if (estado !== "activa") return;
    // Android: deviceorientationabsolute; iOS delivers webkitCompassHeading on deviceorientation
    window.addEventListener("deviceorientationabsolute", onOrientation);
    window.addEventListener("deviceorientation", onOrientation);
    return () => {
      window.removeEventListener("deviceorientationabsolute", onOrientation);
      window.removeEventListener("deviceorientation", onOrientation);
    };
  }, [estado, onOrientation]);

  // must run inside the click handler: iOS only grants motion permission on a user gesture
  const activar = async () => {
    const ev = (typeof DeviceOrientationEvent === "undefined" ? {} : DeviceOrientationEvent) as { requestPermission?: () => Promise<string> };
    setEstado((await requestHeadingPermission(ev)) === "granted" ? "activa" : "denegada");
  };

  const pos: MesaPos[] = useMemo(
    () => mesas.map((m) => ({ lugar_id: m.lugar_id, nombre: m.nombre, x: m.plano_x, y: m.plano_y, cuentaPedida: m.estado === "cuenta" })),
    [mesas],
  );
  // the phone stands at the centre of the plan until the owner calibrates (offset) from the panel
  const origin = useMemo(() => {
    const n = Math.max(pos.length, 1);
    return { x: pos.reduce((s, p) => s + p.x, 0) / n, y: pos.reduce((s, p) => s + p.y, 0) / n };
  }, [pos]);
  const candidatos = useMemo(
    () => (heading === null ? [] : pickCandidates(pos, heading, { origin, offset, rotacionPlano: 0 })),
    [pos, heading, origin, offset],
  );
  const enMapa: MesaEnMapa[] = useMemo(
    () => mesas.map((m) => ({ lugar_id: m.lugar_id, nombre: m.nombre, plano_x: m.plano_x, plano_y: m.plano_y, estado: m.estado })),
    [mesas],
  );

  return (
    <PageLayout
      recipe="map"
      header={<PageHeader title="Brújula" subtitle="Apunta el teléfono a una mesa" actions={<DemoBadge />} />}
      stage={
        <div className="rounded-[var(--radius-lg)] border border-line bg-sunken p-2 md:p-4">
          {error ? (
            <p role="alert" className="p-6 text-center text-text-2">
              No pudimos cargar el mapa. Reintenta en un momento.
            </p>
          ) : (
            <VenueMap mesas={enMapa} seleccion={candidatos[0]?.lugar_id ?? null} />
          )}
          <div className="px-2 pt-2">
            <Legend items={LEGEND} size="sm" />
          </div>
        </div>
      }
      panel={
        <>
          {!seguro && (
            <p role="alert" className="rounded-[var(--radius-lg)] border border-line bg-surface p-4 text-sm text-text">
              La brújula necesita HTTPS. Abre esta página con una dirección https:// para usar el sensor.
            </p>
          )}
          <Surface size="sm">
            <SectionHeader title="Sensor" size="sm" aside={heading !== null && <Chip size="sm">{Math.round(heading)}°</Chip>} />
            {estado === "denegada" && <p className="mt-2 text-sm text-text-2">Permiso de movimiento denegado. Actívalo en los ajustes del navegador.</p>}
            {estado !== "activa" && (
              <Button variant="primary" className="mt-3" onClick={activar} disabled={!seguro}>
                Activar brújula
              </Button>
            )}
            <label className="mt-3 flex items-center gap-2 text-sm text-text-2">
              Ajuste (°)
              <input
                type="number"
                value={offset}
                onChange={(e) => setOffset(Number(e.target.value) || 0)}
                className="h-9 w-24 rounded-[var(--radius-md)] border border-line bg-surface px-2 text-text"
              />
            </label>
          </Surface>
          <Surface size="sm">
            <SectionHeader title="Mesa en esa dirección" size="sm" />
            {candidatos.length === 0 ? (
              <p className="mt-2 text-sm text-text-2">{estado === "activa" ? "Mueve el teléfono para apuntar." : "Activa la brújula para empezar."}</p>
            ) : (
              <ul className="mt-2 flex flex-col gap-2">
                {candidatos.map((c, i) => (
                  <li key={c.lugar_id} className="flex items-center justify-between text-sm text-text">
                    <span>{c.nombre}</span>
                    {c.cuentaPedida ? <Chip size="sm">Pidió la cuenta</Chip> : i === 0 && candidatos.length === 1 ? <Chip size="sm">Esta</Chip> : null}
                  </li>
                ))}
              </ul>
            )}
          </Surface>
        </>
      }
    />
  );
}
