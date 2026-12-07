import { useCallback, useEffect, useState } from "react";

import { useRealtime } from "../../lib/realtime";
import { Button, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Stat, Surface, pesos } from "../../lib/ui";

export type Ticket = {
  sesion_id: number;
  negocio: string;
  lugar: string;
  estado: string;
  lineas: { producto_id: number; nombre: string; cantidad: number; precio_unitario_cents: number; subtotal_cents: number }[];
  subtotal_cents: number;
  propina_cents: number;
  total_cents: number;
  referencias: string[];
};

type Props = {
  sesionId: string;
  /** What the customer was charged (cents) and by whom: the waiting hero. */
  monto?: number;
  negocio?: string;
  /** Cobro method and the fallbacks returned by POST /sesiones/{id}/cobrar. */
  metodo?: string;
  qrUrl?: string;
  linkUrl?: string;
  /** Sample state: no server, labelled. */
  demo?: boolean;
};

const SAMPLE: Ticket = {
  sesion_id: 1,
  negocio: "El Fogón",
  lugar: "Mesa 4",
  estado: "PAGADA",
  lineas: [
    { producto_id: 1, nombre: "Taco al pastor", cantidad: 4, precio_unitario_cents: 2800, subtotal_cents: 11200 },
    { producto_id: 2, nombre: "Taco de suadero", cantidad: 2, precio_unitario_cents: 3000, subtotal_cents: 6000 },
    { producto_id: 3, nombre: "Horchata grande", cantidad: 1, precio_unitario_cents: 800, subtotal_cents: 800 },
    { producto_id: 4, nombre: "Jarrito", cantidad: 1, precio_unitario_cents: 400, subtotal_cents: 400 },
  ],
  subtotal_cents: 18400,
  propina_cents: 1840,
  total_cents: 20240,
  referencias: ["DEMO-0001"],
};

type Load = { kind: "loading" } | { kind: "waiting" } | { kind: "error" } | { kind: "ticket"; ticket: Ticket };

export function Pago({ sesionId, monto, negocio, metodo, qrUrl, linkUrl, demo }: Props) {
  const [load, setLoad] = useState<Load>(demo ? { kind: "ticket", ticket: SAMPLE } : { kind: "loading" });
  const [notReceived, setNotReceived] = useState(false);
  const { last } = useRealtime<{ estado?: string }>(demo ? null : `sesion:${sesionId}`);

  const fetchTicket = useCallback(async () => {
    try {
      const response = await fetch(`/api/sesiones/${sesionId}/ticket`);
      if (response.status === 403) return setLoad({ kind: "waiting" });
      if (!response.ok) return setLoad({ kind: "error" });
      setLoad({ kind: "ticket", ticket: (await response.json()) as Ticket });
    } catch {
      setLoad({ kind: "error" });
    }
  }, [sesionId]);

  useEffect(() => {
    if (!demo) void fetchTicket();
  }, [demo, fetchTicket]);

  // Any live event of this table may mean "paid": ask the server, which is the one that knows.
  useEffect(() => {
    if (last && !demo) void fetchTicket();
  }, [last, demo, fetchTicket]);

  if (load.kind === "loading") {
    return (
      <PageLayout recipe="detail" header={<PageHeader title="Tu pago" />}>
        <p role="status" className="text-text-2">
          Cargando…
        </p>
      </PageLayout>
    );
  }

  if (load.kind === "error") {
    return (
      <PageLayout recipe="detail" header={<PageHeader title="Tu pago" />}>
        <Surface>
          <p role="alert">No pudimos cargar tu ticket. Revisa tu conexión e intenta de nuevo.</p>
          <div className="mt-4">
            <Button onClick={() => void fetchTicket()}>Reintentar</Button>
          </div>
        </Surface>
      </PageLayout>
    );
  }

  if (load.kind === "waiting") {
    const showFallback = metodo === "codi_qr" || metodo === "link" || notReceived;
    const hero =
      monto !== undefined
        ? `Revisa tu app del banco: cobro de ${pesos(monto)} de ${negocio ?? "el negocio"}`
        : "Revisa tu app del banco para aprobar el cobro";
    return (
      <PageLayout recipe="detail" header={<PageHeader title="Tu pago" />}>
        <Surface>
          <div className="flex items-center justify-between gap-3">
            <Chip tone="accent" size="sm">
              Esperando confirmación
            </Chip>
            {demo && <DemoBadge />}
          </div>
          {monto !== undefined && (
            <p className="tnum mt-5 text-5xl font-semibold leading-none tracking-tight">{pesos(monto)}</p>
          )}
          <h2 className="mt-3 text-xl font-semibold leading-tight">{hero}</h2>
          <p className="mt-2 text-text-2" role="status">
            Esta pantalla se convierte en tu ticket al pagar.
          </p>
          {showFallback && (qrUrl || linkUrl) && (
            <div className="mt-4 flex flex-col items-center gap-3 border-t border-line pt-4">
              <SectionHeader title="O paga con CoDi" />
              {qrUrl && <img src={qrUrl} alt="Código QR de CoDi" className="size-40 rounded-lg bg-white p-2" />}
              {linkUrl && (
                <a
                  className="inline-flex h-11 items-center rounded-full bg-accent px-5 font-medium text-accent-ink"
                  href={linkUrl}
                  rel="noreferrer"
                >
                  Abrir enlace de pago
                </a>
              )}
            </div>
          )}
          {!showFallback && (
            <div className="mt-4">
              <Button onClick={() => setNotReceived(true)}>No me llegó</Button>
            </div>
          )}
        </Surface>
      </PageLayout>
    );
  }

  const t = load.ticket;
  return (
    <PageLayout
      recipe="detail"
      header={
        <div className="flex items-center justify-between gap-3">
          <PageHeader title="Tu ticket" subtitle={`${t.negocio} · ${t.lugar}`} />
          {demo && <DemoBadge />}
        </div>
      }
    >
      <Surface>
        <div className="flex items-end justify-between gap-3">
          <Stat label="Total pagado" value={pesos(t.total_cents)} tone="ok" />
          <Chip tone="ok" size="sm">
            Pagado · CoDi
          </Chip>
        </div>
        {t.lineas.length === 0 ? (
          <p className="mt-5 text-text-2">Esta cuenta no tiene consumos registrados.</p>
        ) : (
          <ul className="mt-5 divide-y divide-line border-y border-line">
            {t.lineas.map((l) => (
              <li key={l.producto_id} className="flex items-baseline justify-between gap-3 py-3">
                <span>
                  <span className="tnum mr-2 text-text-2">{l.cantidad}×</span>
                  <span>{l.nombre}</span>
                </span>
                <span className="tnum">{pesos(l.subtotal_cents)}</span>
              </li>
            ))}
          </ul>
        )}
        <dl className="mt-4 flex flex-col gap-1.5">
          <div className="flex justify-between">
            <dt className="text-text-2">Subtotal</dt>
            <dd className="tnum">{pesos(t.subtotal_cents)}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-text-2">Propina</dt>
            <dd className="tnum">{pesos(t.propina_cents)}</dd>
          </div>
          <div className="flex justify-between font-semibold">
            <dt>Total</dt>
            <dd className="tnum">{pesos(t.total_cents)}</dd>
          </div>
        </dl>
        {t.referencias.length > 0 && (
          <p className="mt-4 text-sm text-text-2">
            Referencia CoDi:{" "}
            {t.referencias.map((r) => (
              <span key={r} className="tnum mr-2">
                {r}
              </span>
            ))}
          </p>
        )}
        <p className="mt-3 text-xs text-text-2">Precios congelados al pedir.</p>
      </Surface>
    </PageLayout>
  );
}
