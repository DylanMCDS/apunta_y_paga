import { useCallback, useEffect, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Participante = { participante_id: number; cobro_id?: number | null; nombre: string; monto_cents: number; cobro_estado: string | null; pagado: boolean };
type Mesa = { nombre: string; sesion_id: number | null; participantes: Participante[] };
type Metodo = "efectivo" | "terminal";

const COBRO_ABIERTO = ["CREADO", "ENVIADO", "PENDIENTE"];
const ETIQUETA: Record<Metodo, string> = { efectivo: "en efectivo", terminal: "en terminal" };

/** Staff marks a cash or own-terminal payment per person (APY-078 over POST /cobros/{id}/marcar-pagado); always asks first. */
export function PagoManual({ sesionId }: { sesionId: string }) {
  const [mesa, setMesa] = useState<Mesa | null>(null);
  const [fallo, setFallo] = useState(false);
  const [pide, setPide] = useState<{ p: Participante; metodo: Metodo } | null>(null);
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState(false);

  const cargar = useCallback(() => {
    api<{ mesas: Mesa[] }>("/negocio/mapa")
      .then((m) => {
        setMesa(m.mesas.find((x) => String(x.sesion_id) === sesionId) ?? null);
        setFallo(false);
      })
      .catch(() => setFallo(true));
  }, [sesionId]);
  useEffect(cargar, [cargar]);

  const { last } = useRealtime(`sesion/${sesionId}`);
  useEffect(() => {
    if (last) cargar();
  }, [last, cargar]);

  const confirmar = () => {
    if (!pide || pide.p.cobro_id == null || enviando) return;
    setEnviando(true);
    setError(false);
    api(`/cobros/${pide.p.cobro_id}/marcar-pagado`, { method: "POST", body: JSON.stringify({ metodo: pide.metodo }) })
      .then(() => {
        setPide(null);
        cargar();
      })
      .catch(() => setError(true))
      .finally(() => setEnviando(false));
  };

  const pendientes = (mesa?.participantes ?? []).filter((p) => !p.pagado && p.cobro_id != null && COBRO_ABIERTO.includes(p.cobro_estado ?? ""));

  return (
    <PageLayout recipe="detail" header={<PageHeader title={mesa ? `Pagos en ${mesa.nombre}` : "Pagos de la mesa"} />}>
      {fallo && (
        <Surface>
          <p>No pudimos cargar la mesa.</p>
        </Surface>
      )}
      {mesa && (
        <Surface>
          <SectionHeader title="Pagó en efectivo / terminal" />
          <ul className="mt-4 flex flex-col gap-4">
            {mesa.participantes.map((p) => (
              <li key={p.participante_id} className="flex flex-wrap items-center justify-between gap-2">
                <span>
                  <span className="font-semibold">{p.nombre}</span> <span className="tnum text-text-2">{pesos(p.monto_cents)}</span>
                </span>
                {p.pagado ? (
                  <Chip tone="ok">Pagado</Chip>
                ) : pendientes.includes(p) ? (
                  <span className="flex gap-2">
                    <Button size="sm" onClick={() => setPide({ p, metodo: "efectivo" })}>
                      Pagó en efectivo
                    </Button>
                    <Button size="sm" onClick={() => setPide({ p, metodo: "terminal" })}>
                      Pagó en terminal
                    </Button>
                  </span>
                ) : (
                  <Chip>Sin cobro</Chip>
                )}
              </li>
            ))}
          </ul>
          {pide && (
            <div role="alertdialog" aria-label="Confirmar pago" className="mt-5 rounded-[var(--radius-md)] border border-line bg-sunken p-4">
              <p className="font-semibold">{`¿Confirmas que ${pide.p.nombre} pagó ${pesos(pide.p.monto_cents)} ${ETIQUETA[pide.metodo]}?`}</p>
              <p className="mt-1 text-sm text-text-2">Queda registrado a tu nombre y no se puede deshacer aquí.</p>
              {error && (
                <p role="alert" className="mt-2 text-sm">
                  No se pudo registrar el pago. Intenta de nuevo.
                </p>
              )}
              <div className="mt-3 flex gap-2">
                <Button variant="primary" disabled={enviando} onClick={confirmar}>
                  Sí, ya pagó
                </Button>
                <Button variant="ghost" onClick={() => setPide(null)}>
                  Cancelar
                </Button>
              </div>
            </div>
          )}
        </Surface>
      )}
    </PageLayout>
  );
}
