import { useCallback, useEffect, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Chip, SectionHeader, Surface, pesos } from "../../lib/ui";
import type { MesaCtx, MesaTab } from "../../lib/ui/slots";

type Linea = { id: number; nombre: string; cantidad: number; subtotal_cents: number; asignado_a: number[] };
type Cargos = { estado: string; participantes: { id: number; nombre: string }[]; lineas: Linea[]; demo_data?: boolean };

const EDITABLE = ["ABIERTA", "CUENTA_PEDIDA"];

/**
 * What each person owes so far, same as the billing split (por consumo): a line splits evenly among
 * its people (everyone at the table if nobody is assigned) and the leftover cents go to the first one.
 */
export function partes(lineas: Linea[], todos: number[] = []): Record<number, number> {
  const out: Record<number, number> = {};
  for (const id of todos) out[id] = 0;
  for (const l of lineas) {
    const asignados = l.asignado_a.filter((id) => todos.length === 0 || todos.includes(id));
    const ids = asignados.length > 0 ? asignados : todos;
    if (ids.length === 0) continue;
    const base = Math.floor(l.subtotal_cents / ids.length);
    const resto = l.subtotal_cents - base * ids.length;
    ids.forEach((id) => {
      out[id] = (out[id] ?? 0) + base;
    });
    out[ids[0]] += resto;
  }
  return out;
}

function Mesa({ sesionId, participanteId }: MesaCtx) {
  const [data, setData] = useState<Cargos | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState<Set<number>>(new Set());
  const { last } = useRealtime(sesionId != null ? `sesion:${sesionId}` : null);

  const load = useCallback(() => {
    if (sesionId == null) return;
    api<Cargos>(`/sesiones/${sesionId}/cargos`)
      .then((d) => {
        setData(d);
        setError(null);
      })
      .catch(() => setError("No pudimos cargar la cuenta. Intenta de nuevo."));
  }, [sesionId]);

  // first load, and again on every live event of this table
  useEffect(load, [load, last]);

  if (sesionId == null || participanteId == null) {
    return (
      <Surface>
        <p className="text-text-2">Únete a la mesa para marcar lo que consumiste.</p>
      </Surface>
    );
  }
  if (error && !data) {
    return (
      <Surface>
        <p role="alert" className="text-text-2">{error}</p>
      </Surface>
    );
  }
  if (!data) {
    return (
      <Surface>
        <p className="text-text-2" aria-busy="true">Cargando la cuenta…</p>
      </Surface>
    );
  }
  if (data.lineas.length === 0) {
    return (
      <Surface>
        <p className="text-text-2">Aún no hay consumo en la cuenta. Cuando se confirme un pedido aparecerá aquí.</p>
      </Surface>
    );
  }

  const locked = !EDITABLE.includes(data.estado);
  const running = partes(data.lineas, data.participantes.map((p) => p.id));

  const toggle = async (l: Linea) => {
    const before = l.asignado_a;
    const mine = before.includes(participanteId);
    const ids = mine ? before.filter((i) => i !== participanteId) : [...before, participanteId];
    setPending((p) => new Set(p).add(l.id));
    try {
      await api(`/cargos/${l.id}/asignacion`, { method: "PATCH", body: JSON.stringify({ participante_ids: ids }) });
      // Merge into the CURRENT state, never a captured snapshot: only this row, and only if the
      // server state did not already move on (a newer live event wins).
      setData((cur) =>
        cur && EDITABLE.includes(cur.estado)
          ? {
              ...cur,
              lineas: cur.lineas.map((x) =>
                x.id === l.id && x.asignado_a.join() === before.join() ? { ...x, asignado_a: ids } : x,
              ),
            }
          : cur,
      );
      setError(null);
    } catch {
      setError("No se pudo guardar el cambio. Revisa tu conexión e intenta de nuevo.");
    } finally {
      setPending((p) => {
        const n = new Set(p);
        n.delete(l.id);
        return n;
      });
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <Surface>
        <SectionHeader title="Tu parte hasta ahora" />
        <p data-testid="mi-parte" className="tnum mt-2 text-2xl font-semibold">
          {pesos(running[participanteId] ?? 0)}
        </p>
        <ul className="mt-3 flex flex-wrap gap-2">
          {data.participantes.map((p) => (
            <li key={p.id}>
              <Chip tone={p.id === participanteId ? "accent" : "neutral"}>
                {p.nombre}: <span data-testid={`parte-${p.id}`} className="tnum">{pesos(running[p.id] ?? 0)}</span>
              </Chip>
            </li>
          ))}
        </ul>
      </Surface>

      {locked && (
        <p className="text-sm text-text-2">La cuenta ya no admite cambios porque se está cobrando.</p>
      )}
      {error && <p role="alert" className="text-sm text-text-2">{error}</p>}

      <Surface>
        <SectionHeader title="La cuenta" />
        <ul className="mt-2 divide-y divide-line">
          {data.lineas.map((l) => {
            const mine = l.asignado_a.includes(participanteId);
            return (
              <li key={l.id} className="flex items-center justify-between gap-3 py-3">
                <div className="min-w-0">
                  <p className="truncate font-medium">{l.cantidad} × {l.nombre}</p>
                  <p className="tnum text-sm text-text-2">
                    {pesos(l.subtotal_cents)}
                    {l.asignado_a.length === 0 && " · Sin asignar: se reparte entre todos"}
                  </p>
                </div>
                <button
                  type="button"
                  role="switch"
                  aria-checked={mine}
                  aria-label={`Es mío: ${l.nombre}`}
                  disabled={locked || pending.has(l.id)}
                  onClick={() => void toggle(l)}
                  className={`min-h-11 shrink-0 rounded-full border px-4 text-sm font-semibold disabled:opacity-50 ${
                    mine ? "border-2 border-text bg-sunken text-text" : "border-line text-text-2"
                  }`}
                >
                  {mine ? "✓ Es mío" : "Es mío"}
                </button>
              </li>
            );
          })}
        </ul>
      </Surface>
    </div>
  );
}

export const mesaTab: MesaTab = { id: "mesa", label: "Mesa", order: 10, Component: Mesa };
