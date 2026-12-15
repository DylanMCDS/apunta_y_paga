import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, SectionHeader, Surface } from "../../lib/ui/kit";

export type ItemCocina = { id: number; nombre: string; cantidad: number; nota?: string | null };
export type Comanda = {
  id: number;
  sesion_id: number;
  estado: string;
  nota: string | null;
  mesa?: string;
  items?: ItemCocina[];
};

const REFRESCO_MS = 5000;
const ESTADOS = ["ACEPTADO", "EN_PREPARACION"];

function Ticket({ comanda, onDone }: { comanda: Comanda; onDone: () => void }) {
  const [enVuelo, setEnVuelo] = useState(false);
  const enVueloRef = useRef(false);
  const [error, setError] = useState("");
  const enPreparacion = comanda.estado === "EN_PREPARACION";

  async function enviar(ruta: "preparar" | "entregar") {
    if (enVueloRef.current) return;
    enVueloRef.current = true;
    setEnVuelo(true);
    setError("");
    try {
      await api(`/pedidos/${comanda.id}/${ruta}`, { method: "POST" });
      onDone();
    } catch {
      setError("No se pudo guardar. Intenta de nuevo.");
      enVueloRef.current = false;
      setEnVuelo(false);
    }
  }

  return (
    <Surface className="flex h-full flex-col">
      <div className="flex items-start justify-between gap-2">
        <p className="text-5xl font-semibold leading-none">{comanda.mesa ?? `Sesión ${comanda.sesion_id}`}</p>
        <span className="shrink-0 text-base font-semibold">
          <Chip tone={enPreparacion ? "warn" : undefined}>{enPreparacion ? "En preparación" : "Nueva"}</Chip>
        </span>
      </div>
      <ul className="mt-4 flex-1 space-y-3">
        {(comanda.items ?? []).map((item) => (
          <li key={item.id} className="text-3xl leading-tight">
            <span className="font-mono font-semibold tabular-nums">{item.cantidad}×</span> {item.nombre}
            {item.nota && <span className="block text-xl font-semibold text-text">{item.nota}</span>}
          </li>
        ))}
      </ul>
      {comanda.nota && <p className="mt-3 text-xl font-medium text-text">{comanda.nota}</p>}
      {error && <p role="alert" className="mt-2 text-base">{error}</p>}
      <div className="mt-5">
        {enPreparacion ? (
          <Button variant="primary" className="h-14 w-full text-2xl" disabled={enVuelo} onClick={() => enviar("entregar")}>
            Listo
          </Button>
        ) : (
          <Button className="h-14 w-full text-2xl" disabled={enVuelo} onClick={() => enviar("preparar")}>
            En preparación
          </Button>
        )}
      </div>
    </Surface>
  );
}

/** Accepted orders for the kitchen, oldest first, live. Moves the pedido to EN_PREPARACION / ENTREGADO. */
export function Cocina({ negocioId }: { negocioId: number | null }) {
  const [comandas, setComandas] = useState<Comanda[]>();
  const [error, setError] = useState(false);
  const { last } = useRealtime(negocioId ? `negocio:${negocioId}` : null);

  const cargar = useCallback(() => {
    Promise.all(ESTADOS.map((e) => api<Comanda[]>(`/pedidos?estado=${e}`)))
      .then((listas) => {
        if (!listas.every(Array.isArray)) throw new Error("respuesta inesperada");
        setComandas(listas.flat().sort((a, b) => a.id - b.id));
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
    <section aria-label="Comandas de cocina" className="space-y-3">
      <SectionHeader title="Comandas" aside={comandas ? <Chip>{comandas.length}</Chip> : undefined} />
      {!comandas && !error && <p className="text-text-2">Cargando comandas…</p>}
      {error && !comandas && (
        <Surface size="sm">
          <p role="alert">No se pudieron cargar las comandas.</p>
          <Button className="mt-3" size="sm" onClick={cargar}>
            Reintentar
          </Button>
        </Surface>
      )}
      {comandas?.length === 0 && (
        <Surface size="sm">
          <p className="font-medium">Sin comandas en cocina</p>
          <p className="text-sm text-text-2">Los pedidos aceptados aparecen aquí al instante.</p>
        </Surface>
      )}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {comandas?.map((c) => <Ticket key={c.id} comanda={c} onDone={cargar} />)}
      </div>
    </section>
  );
}
