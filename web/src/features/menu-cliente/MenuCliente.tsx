import { useCallback, useEffect, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, SectionHeader, Surface, pesos, type Tone } from "../../lib/ui";

type Producto = { id: number; nombre: string; descripcion: string | null; precio_base: number; precio_a_confirmar: boolean };
type Seccion = { id: number | null; nombre: string; productos: Producto[] };
type Linea = { producto_id: number; nombre: string; cantidad: number; subtotal_cents: number };
type Pedido = { id: number; estado: string; total_cents: number; motivo: string | null };
type Carrito = { negocio_id: number; items: Linea[]; total_cents: number; pedidos: Pedido[] };

const ESTADO: Record<string, { label: string; tone: Tone }> = {
  PENDIENTE: { label: "Pendiente", tone: "warn" },
  ACEPTADO: { label: "Aceptado", tone: "accent" },
  EN_PREPARACION: { label: "🍳 En preparación", tone: "accent" }, // design-lint: ok · label required verbatim by idea §6.4
  ENTREGADO: { label: "Entregado", tone: "ok" },
  RECHAZADO: { label: "Rechazado", tone: "bad" },
};

/** The customer who does not chat: menu sections with "Agregar", the cart (totals from the backend) and live order status. */
export function MenuCliente({ sesionId, participanteId }: { sesionId: number | null; participanteId: number | null }) {
  const base = sesionId != null && participanteId != null ? `/sesiones/${sesionId}/carrito` : null;
  const [carrito, setCarrito] = useState<Carrito | null>(null);
  const [secciones, setSecciones] = useState<Seccion[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ocupado, setOcupado] = useState(false);
  const { last } = useRealtime(sesionId != null ? `sesion/${sesionId}` : null);

  const cargar = useCallback(async () => {
    if (!base) return;
    try {
      setCarrito(await api<Carrito>(`${base}?participante_id=${participanteId}`));
    } catch {
      setError("No pudimos cargar tu pedido. Pídelo al mesero.");
    }
  }, [base, participanteId]);

  useEffect(() => {
    void cargar();
  }, [cargar, last]); // every live event on the session refreshes the order status

  const negocioId = carrito?.negocio_id;
  useEffect(() => {
    if (negocioId == null) return;
    api<{ secciones: Seccion[] }>(`/negocios/${negocioId}/menu`)
      .then((m) => setSecciones(m.secciones))
      .catch(() => setError("No pudimos cargar el menú. Pídelo al mesero."));
  }, [negocioId]);

  const cantidad = (id: number) => carrito?.items.find((i) => i.producto_id === id)?.cantidad ?? 0;

  async function poner(productoId: number, nueva: number) {
    if (!base || ocupado) return;
    setOcupado(true);
    setError(null);
    try {
      setCarrito(await api<Carrito>(base, { method: "PATCH", body: JSON.stringify({ participante_id: participanteId, producto_id: productoId, cantidad: nueva }) }));
    } catch {
      setError("No pudimos actualizar tu carrito. Intenta de nuevo.");
    } finally {
      setOcupado(false);
    }
  }

  async function enviar() {
    if (!base || ocupado) return;
    setOcupado(true);
    setError(null);
    try {
      await api(`${base}/enviar`, { method: "POST", body: JSON.stringify({ participante_id: participanteId }) });
      await cargar();
    } catch {
      setError("No pudimos enviar tu pedido. Intenta de nuevo o avisa al mesero.");
    } finally {
      setOcupado(false);
    }
  }

  if (!base) return <Surface><p className="text-text-2">Únete a la mesa para pedir desde aquí.</p></Surface>;

  return (
    <div className="flex flex-col gap-4">
      {error && (
        <p role="alert" className="text-sm text-bad">
          {error}
        </p>
      )}
      {carrito && carrito.pedidos.length > 0 && (
        <Surface>
          <SectionHeader title="Tus pedidos" />
          <ul className="mt-3 divide-y divide-line" aria-live="polite">
            {carrito.pedidos.map((p) => {
              const e = ESTADO[p.estado] ?? { label: p.estado, tone: "neutral" as Tone };
              return (
                <li key={p.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <span>Pedido #{p.id}</span>
                  <span className="flex items-center gap-3">
                    <span className="tnum">{pesos(p.total_cents)}</span>
                    <Chip tone={e.tone}>{e.label}</Chip>
                  </span>
                  {p.motivo && <span className="basis-full text-sm text-bad">Motivo: {p.motivo}</span>}
                </li>
              );
            })}
          </ul>
        </Surface>
      )}
      {secciones === null ? (
        <Surface>
          <p role="status" className="text-text-2">
            Cargando…
          </p>
        </Surface>
      ) : secciones.length === 0 ? (
        <Surface>
          <p className="text-text-2">Todavía no hay productos publicados.</p>
        </Surface>
      ) : (
        secciones.map((s) => (
          <Surface key={s.id ?? "otros"}>
            <SectionHeader title={s.nombre} />
            <ul className="mt-3 divide-y divide-line">
              {s.productos.map((p) => {
                const n = cantidad(p.id);
                return (
                  <li key={p.id} className="flex items-center justify-between gap-3 py-3">
                    <span className="min-w-0">
                      <span className="block">{p.nombre}</span>
                      <span className="tnum text-sm text-text-2">{p.precio_a_confirmar ? "Precio a confirmar" : pesos(p.precio_base)}</span>
                    </span>
                    {p.precio_a_confirmar ? (
                      <span className="text-sm text-text-2">Pídelo al mesero</span>
                    ) : n === 0 ? (
                      <Button size="sm" variant="secondary" disabled={ocupado} aria-label={`Agregar ${p.nombre}`} onClick={() => poner(p.id, 1)}>
                        Agregar
                      </Button>
                    ) : (
                      <span className="flex items-center gap-2">
                        <Button size="sm" variant="secondary" disabled={ocupado} aria-label={`Quitar uno de ${p.nombre}`} onClick={() => poner(p.id, n - 1)}>
                          −
                        </Button>
                        <span className="tnum w-6 text-center font-semibold" data-testid={`cant-${p.id}`}>
                          {n}
                        </span>
                        <Button size="sm" variant="secondary" disabled={ocupado || n >= 99} aria-label={`Agregar otro ${p.nombre}`} onClick={() => poner(p.id, n + 1)}>
                          +
                        </Button>
                      </span>
                    )}
                  </li>
                );
              })}
            </ul>
          </Surface>
        ))
      )}
      <Surface>
        <div className="flex items-baseline justify-between gap-3">
          <span className="text-text-2">Total del carrito</span>
          <span data-testid="total-carrito" className="tnum text-xl font-semibold">
            {pesos(carrito?.total_cents ?? 0)}
          </span>
        </div>
        <Button variant="primary" className="mt-4 w-full" disabled={ocupado || !carrito || carrito.items.length === 0} onClick={enviar}>
          Enviar pedido
        </Button>
        <p className="mt-2 text-xs text-text-2">Tu pedido no sale hasta que lo envíes.</p>
      </Surface>
    </div>
  );
}
