import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, SectionHeader, Surface } from "../../lib/ui/kit";
import { pesos } from "../../lib/ui/money";

export type Item = { id: number; nombre: string; cantidad: number };
export type Pedido = {
  id: number;
  sesion_id: number;
  participante_id: number | null;
  estado: string;
  nota: string | null;
  total_cents: number;
  mesa?: string;
  cliente?: string;
  items?: Item[];
  posible_duplicado?: boolean;
  duplicado_de?: string;
};

const REFRESCO_MS = 5000;

function PedidoCard({ pedido, onDone, destacado }: { pedido: Pedido; onDone: () => void; destacado: boolean }) {
  const [enVuelo, setEnVuelo] = useState(false);
  const enVueloRef = useRef(false);
  const [error, setError] = useState("");
  const [modificando, setModificando] = useState(false);
  const [quitados, setQuitados] = useState<number[]>([]);
  const [motivo, setMotivo] = useState("");

  async function enviar(ruta: string, body?: unknown) {
    if (enVueloRef.current) return;
    enVueloRef.current = true;
    setEnVuelo(true);
    setError("");
    try {
      await api(`/pedidos/${pedido.id}/${ruta}`, { method: "POST", ...(body ? { body: JSON.stringify(body) } : {}) });
      onDone();
    } catch {
      setError("No se pudo guardar. Intenta de nuevo.");
      enVueloRef.current = false;
      setEnVuelo(false);
    }
  }

  const restantes = (pedido.items ?? []).filter((i) => !quitados.includes(i.id));
  const puedeGuardar = motivo.trim() !== "" && restantes.length > 0 && quitados.length > 0;

  return (
    <Surface>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <p className="font-medium">
            {pedido.mesa ?? `Sesión ${pedido.sesion_id}`}
            {pedido.cliente ? ` · ${pedido.cliente}` : ""}
          </p>
          {pedido.nota && <p className="text-sm text-text-2">{pedido.nota}</p>}
        </div>
        <span className={`font-mono font-semibold tabular-nums ${destacado ? "text-[length:var(--text-xl)] leading-none sm:text-[length:var(--text-2xl)]" : "text-[length:var(--text-lg)]"}`}>
          {pesos(pedido.total_cents)}
        </span>
      </div>

      {pedido.posible_duplicado && (
        <p className="mt-2">
          <Chip tone="warn">¿Es el mismo que pidió {pedido.duplicado_de ?? "otro cliente"} por chat?</Chip>
        </p>
      )}

      {modificando && (
        <div className="mt-3 space-y-2">
          {(pedido.items ?? []).map((item) => (
            <label key={item.id} className="flex items-center gap-3 py-1 text-sm">
              <input
                className="size-5 accent-[var(--accent)]"
                type="checkbox"
                checked={quitados.includes(item.id)}
                onChange={() =>
                  setQuitados((q) => (q.includes(item.id) ? q.filter((x) => x !== item.id) : [...q, item.id]))
                }
              />
              Quitar {item.cantidad}× {item.nombre}
            </label>
          ))}
          <label className="block text-sm">
            Motivo
            <input
              className="mt-1 block h-11 w-full rounded-[var(--radius-sm)] border border-line bg-surface px-3 text-base focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              value={motivo}
              onChange={(e) => setMotivo(e.target.value)}
            />
          </label>
        </div>
      )}

      {error && <p role="alert" className="mt-2 text-sm">{error}</p>}

      {modificando ? (
        <div className="mt-3 grid grid-cols-2 gap-2">
          <Button
            variant="primary"
            className="min-w-0 px-3"
            disabled={!puedeGuardar || enVuelo}
            onClick={() =>
              enviar("modificar", {
                items: restantes.map((i) => ({ producto_id: i.id, cantidad: i.cantidad })),
                motivo: motivo.trim(),
              })
            }
          >
            Guardar cambio
          </Button>
          <Button className="min-w-0 px-3" disabled={enVuelo} onClick={() => setModificando(false)}>
            Cancelar
          </Button>
        </div>
      ) : (
        <div className="mt-3 grid grid-cols-3 gap-2">
          <Button variant={destacado ? "primary" : "secondary"} className="min-w-0 px-2" disabled={enVuelo} onClick={() => enviar("aceptar")}>
            Aceptar
          </Button>
          <Button className="min-w-0 px-2" disabled={enVuelo} onClick={() => setModificando(true)}>
            Modificar
          </Button>
          <Button className="min-w-0 px-2" disabled={enVuelo} onClick={() => enviar("rechazar")}>
            Rechazar
          </Button>
        </div>
      )}
    </Surface>
  );
}

/** Pending chat/waiter orders, live. Accept / modify / reject go to /api/pedidos/:id/*. */
export function Pedidos({ negocioId }: { negocioId: number | null }) {
  const [pedidos, setPedidos] = useState<Pedido[]>();
  const [error, setError] = useState(false);
  const { last } = useRealtime(negocioId ? `negocio:${negocioId}` : null);

  const cargar = useCallback(() => {
    api<Pedido[]>("/pedidos?estado=PENDIENTE")
      .then((lista) => {
        if (!Array.isArray(lista)) throw new Error("respuesta inesperada");
        setPedidos(lista);
        setError(false);
      })
      .catch(() => setError(true));
  }, []);

  useEffect(() => {
    cargar();
    const timer = setInterval(cargar, REFRESCO_MS);
    return () => clearInterval(timer);
  }, [cargar]);

  useEffect(() => {
    if (last) cargar();
  }, [last, cargar]);

  return (
    <section aria-label="Pedidos pendientes" className="space-y-3">
      <SectionHeader title="Pedidos pendientes" aside={pedidos ? <Chip>{pedidos.length}</Chip> : undefined} />
      {!pedidos && !error && <p className="text-text-2">Cargando pedidos…</p>}
      {error && !pedidos && (
        <Surface size="sm">
          <p role="alert">No se pudieron cargar los pedidos.</p>
          <Button className="mt-3" size="sm" onClick={cargar}>
            Reintentar
          </Button>
        </Surface>
      )}
      {pedidos?.length === 0 && (
        <Surface size="sm">
          <p className="font-medium">Sin pedidos pendientes</p>
          <p className="text-sm text-text-2">Cuando alguien pida por chat o con el mesero, aparece aquí al instante.</p>
        </Surface>
      )}
      {pedidos?.map((p, i) => <PedidoCard key={p.id} pedido={p} onDone={cargar} destacado={i === 0} />)}
    </section>
  );
}
