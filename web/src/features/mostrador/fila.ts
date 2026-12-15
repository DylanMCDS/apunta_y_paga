import { useCallback, useEffect, useState } from "react";

import { useRealtime } from "../../lib/realtime";

export type Turno = { posicion: number; sesion_id: number; nombre: string; listo: boolean; estado: string };

/** Live queue: fetches /api/negocio/fila and refetches on every realtime frame of the business. */
export function useFila(negocioId: number | null): Turno[] | null {
  const [fila, setFila] = useState<Turno[] | null>(null);
  const { last } = useRealtime(negocioId ? `negocio:${negocioId}` : null);
  const load = useCallback(async () => {
    try {
      const res = await fetch("/api/negocio/fila");
      if (res.ok) setFila(((await res.json()) as { fila: Turno[] }).fila);
    } catch {
      /* keep the last known queue */
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load, last]);
  return fila;
}
