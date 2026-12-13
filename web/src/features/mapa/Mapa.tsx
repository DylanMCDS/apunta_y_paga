import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import {
  ChargeCard,
  Chip,
  ESTADO_LABEL,
  ESTADO_VAR,
  Legend,
  PageHeader,
  PageLayout,
  SectionHeader,
  Stat,
  Surface,
  VenueMap,
  pesos,
  type EstadoMesa,
  type MesaEnMapa,
  type Parte,
} from "../../lib/ui";
import { mapaPanels, tableActions } from "../../lib/ui/slots";

const LINK_BTN =
  "inline-flex h-9 items-center justify-center rounded-full border border-line bg-surface px-4 text-sm font-semibold text-text hover:bg-sunken focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

// Owner live map (APY-011). Recipe: map + panel. The server owns the state; every realtime event refetches it.

export type ParticipanteMapa = {
  participante_id: number;
  nombre: string;
  monto_cents: number;
  cobro_estado: string | null;
  pagado: boolean;
};

export type MesaApi = {
  lugar_id: number;
  nombre: string;
  plano_x: number;
  plano_y: number;
  marker_id: number | null;
  estado: EstadoMesa;
  sesion_id: number | null;
  sesion_estado: string | null;
  total_cents: number;
  pagado_cents: number;
  participantes: ParticipanteMapa[];
};

type MapaApi = { negocio_id: number; mesas: MesaApi[] };

const LEGEND = (Object.keys(ESTADO_LABEL) as EstadoMesa[]).map((e) => ({ label: ESTADO_LABEL[e], colorVar: ESTADO_VAR[e] }));

function detalle(m: MesaApi): string | undefined {
  if (m.estado === "libre") return undefined;
  if (m.estado === "pagado") return "liquidada";
  // short enough for the 116-wide label pill: the head count lives in the panel
  return m.total_cents ? pesos(m.total_cents) : undefined;
}

function partes(m: MesaApi): Parte[] {
  return m.participantes.map((p) => ({
    nombre: p.nombre,
    monto_cents: p.monto_cents,
    estado: p.pagado ? "pagado" : p.cobro_estado === "ENVIADO" ? "enviado" : "pendiente",
  }));
}

export function Mapa() {
  const [data, setData] = useState<MapaApi | null>(null);
  const [error, setError] = useState(false);
  const [sel, setSel] = useState<number | null>(null);
  const { last, connected } = useRealtime("negocio");

  // events can fire overlapping GETs; only the newest request may write state, so a slow older reply never rolls a table back
  const seq = useRef(0);
  const cargar = useCallback(() => {
    const mine = ++seq.current;
    api<MapaApi>("/negocio/mapa")
      .then((body) => {
        if (mine !== seq.current) return;
        setData(body);
        setError(false);
      })
      .catch(() => {
        if (mine === seq.current) setError(true);
      });
  }, []);

  // first load, and again on every event the hub relays (participante_unido, cuenta_pedida, cobro.actualizado, …)
  // and on every (re)connect, so an event missed while the socket was down is still picked up
  useEffect(cargar, [cargar, last]);
  useEffect(() => {
    if (connected) cargar();
  }, [cargar, connected]);

  const mesas = useMemo(() => data?.mesas ?? [], [data]);
  const enMapa: MesaEnMapa[] = useMemo(
    () => mesas.map((m) => ({ lugar_id: m.lugar_id, nombre: m.nombre, plano_x: m.plano_x, plano_y: m.plano_y, estado: m.estado, detalle: detalle(m) })),
    [mesas],
  );
  const mesa = mesas.find((m) => m.lugar_id === sel);
  const abiertas = mesas.filter((m) => m.estado !== "libre" && m.estado !== "pagado").length;
  const porCobrar = mesas.reduce((s, m) => s + Math.max(m.total_cents - m.pagado_cents, 0), 0);
  const cobrado = mesas.reduce((s, m) => s + m.pagado_cents, 0);

  return (
    <PageLayout
      recipe="map"
      header={<PageHeader title="El Fogón" subtitle={`${mesas.length} mesas · en vivo`} />}
      stage={
        <div className="rounded-[var(--radius-lg)] border border-line bg-sunken p-2 md:p-4">
          {error && !data ? (
            <p role="alert" className="p-6 text-center text-text-2">
              No pudimos cargar el mapa. Reintenta en un momento.
            </p>
          ) : (
            <VenueMap mesas={enMapa} seleccion={sel} onSelect={setSel} />
          )}
          <div className="px-2 pt-2">
            <Legend items={LEGEND} size="sm" />
          </div>
        </div>
      }
      panel={
        <>
          <div className="grid grid-cols-3 gap-4 rounded-[var(--radius-lg)] border border-line bg-surface p-4">
            <Stat size="sm" label="Mesas abiertas" value={String(abiertas)} />
            <Stat size="sm" label="Por cobrar" value={pesos(porCobrar)} />
            <Stat size="sm" label="Cobrado" value={pesos(cobrado)} tone="ok" />
          </div>
          {mapaPanels.map((p) => (
            <p.Component
              key={p.id}
              mesa={mesa && mesa.sesion_id !== null ? { sesionId: mesa.sesion_id, lugarId: mesa.lugar_id, markerId: mesa.marker_id, nombre: mesa.nombre } : null}
            />
          ))}
          {mesa && mesa.sesion_id !== null && (
            <div className="flex flex-wrap gap-2" aria-label="Acciones de la mesa">
              {[
                ...tableActions.map((a) => ({
                  id: a.id,
                  label: a.label,
                  href: a.href({ sesionId: mesa.sesion_id as number, lugarId: mesa.lugar_id, markerId: mesa.marker_id, nombre: mesa.nombre }),
                })),
                { id: "cobrar", label: "Cobrar", href: "/cobrar" },
              ].map((a) => (
                <a key={a.id} href={a.href} className={LINK_BTN}>
                  {a.label}
                </a>
              ))}
            </div>
          )}
          {mesa && mesa.sesion_id !== null ? (
            <ChargeCard
              mesa={mesa.nombre}
              partes={partes(mesa)}
              total_cents={mesa.total_cents}
              nota={mesa.estado === "cuenta" ? "Pidió la cuenta" : undefined}
              onCobrar={() => location.assign(`/cobrar?mesa=${mesa.marker_id ?? mesa.lugar_id}`)}
            />
          ) : (
            <Surface size="sm">
              <SectionHeader title={mesa?.nombre ?? "Elige una mesa"} size="sm" aside={mesa && <Chip size="sm">{ESTADO_LABEL[mesa.estado]}</Chip>} />
              <p className="mt-2 text-sm text-text-2">{mesa ? "Sin cuenta abierta." : "Toca una mesa del mapa para ver su cuenta y cobrar."}</p>
            </Surface>
          )}
        </>
      }
    />
  );
}
