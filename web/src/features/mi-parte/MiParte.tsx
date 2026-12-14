import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, DemoBadge, SectionHeader, Stat, Surface, pesos } from "../../lib/ui";
import type { MesaCtx } from "../../lib/ui/slots";

type Cuenta = { partes: Record<string, number> };
type Creado = { cobro: { monto: number; estado: string }; demo_data?: boolean };
type Envio = { kind: "idle" } | { kind: "pending" } | { kind: "error" } | { kind: "sent"; monto: number; estado: string; demo: boolean };

const COBRO_ABIERTO = ["CREADO", "ENVIADO", "PENDIENTE"];

/** "Pagar mi parte" and "Pagar por otra persona" (APY-078): the customer's own share through POST /cobros/mi-parte. */
export function MiParte({ sesionId, participanteId, cobro }: MesaCtx) {
  const [partes, setPartes] = useState<Record<string, number>>({});
  const [elegir, setElegir] = useState(false);
  const [envio, setEnvio] = useState<Envio>({ kind: "idle" });
  const enVuelo = useRef(false); // state updates are async: a ref stops a double tap from charging twice

  const cargar = useCallback(() => {
    if (sesionId == null) return;
    api<Cuenta>(`/sesiones/${sesionId}/cuenta`)
      .then((c) => setPartes(c.partes ?? {}))
      .catch(() => {});
  }, [sesionId]);
  // Lazy: the table page's fetch sequence is fixed (Mesa tests), so the split is read only when the picker opens.
  useEffect(() => {
    if (elegir) cargar();
  }, [elegir, cargar]);

  const { last } = useRealtime<{ estado?: string }>(sesionId != null ? `sesion/${sesionId}` : null);
  useEffect(() => {
    if (!last) return;
    if (elegir) cargar();
    setEnvio((e) => (e.kind === "sent" && last.estado ? { ...e, estado: last.estado } : e));
  }, [last, cargar, elegir]);

  const pagar = useCallback(
    (por?: number) => {
      if (enVuelo.current) return;
      enVuelo.current = true;
      setEnvio({ kind: "pending" });
      api<Creado>("/cobros/mi-parte", { method: "POST", body: JSON.stringify(por == null ? {} : { por_participante_id: por }) })
        .then((r) => {
          setElegir(false);
          setEnvio({ kind: "sent", monto: r.cobro.monto, estado: r.cobro.estado, demo: r.demo_data === true });
        })
        .catch(() => {
          enVuelo.current = false; // a failed charge may be tried again
          setEnvio({ kind: "error" });
        });
    },
    [],
  );

  if (sesionId == null || participanteId == null) return null;

  const mia = partes[String(participanteId)];
  const otras = Object.entries(partes).filter(([id]) => id !== String(participanteId));
  const abierto = cobro != null && COBRO_ABIERTO.includes(cobro.estado);

  if (envio.kind === "sent" || abierto) {
    const monto = envio.kind === "sent" ? envio.monto : (cobro as NonNullable<typeof cobro>).monto_cents;
    const estado = envio.kind === "sent" ? envio.estado : (cobro as NonNullable<typeof cobro>).estado;
    return (
      <Surface>
        <SectionHeader title="Pagar mi parte" aside={estado === "PAGADO" ? <Chip tone="ok">Pagado</Chip> : <Chip>Esperando</Chip>} />
        <p className="mt-4 text-lg font-semibold">
          {estado === "PAGADO" ? "Pagado. ¡Gracias!" : `Revisa tu app del banco: cobro de ${pesos(monto)}. Apruébalo ahí para terminar.`}
        </p>
        {envio.kind === "sent" && envio.demo && <DemoBadge />}
      </Surface>
    );
  }

  return (
    <Surface>
      <SectionHeader title="Pagar mi parte" />
      {mia != null && (
        <>
          <div className="mt-4">
            <Stat label="Tu parte de la cuenta, con propina" value={pesos(mia)} />
          </div>
        </>
      )}
      <Button
        variant="primary"
        className="mt-4 w-full"
        disabled={envio.kind === "pending"}
        onClick={() => pagar()}
      >
        {mia != null ? `Pagar mi parte · ${pesos(mia)}` : "Pagar mi parte"}
      </Button>
      {envio.kind === "error" && (
        <p role="alert" className="mt-3 text-sm">
          No se pudo crear el cobro. Intenta de nuevo o avisa al mesero.
        </p>
      )}
      <Button variant="ghost" className="mt-2 w-full" aria-expanded={elegir} onClick={() => setElegir((v) => !v)}>
        Pagar por otra persona
      </Button>
      {elegir && (
        <ul className="mt-3 flex flex-col gap-2" aria-label="Personas sin pagar">
          {otras.length === 0 && <li className="text-sm text-text-2">No hay nadie más con saldo por pagar.</li>}
          {otras.map(([id, monto]) => (
            <li key={id}>
              <Button variant="ghost" className="w-full justify-between" disabled={envio.kind === "pending"} onClick={() => pagar(Number(id))}>
                {`Persona ${id} · ${pesos(monto)}`}
              </Button>
            </li>
          ))}
        </ul>
      )}
    </Surface>
  );
}
