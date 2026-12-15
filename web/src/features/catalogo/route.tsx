import { Minus, Plus, WifiSlash } from "@phosphor-icons/react";
import { useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, DemoBadge, Surface } from "../../lib/ui/kit";
import { pesos } from "../../lib/ui/money";
import { colaGlobal } from "../../lib/offline/queue";
import { useOffline } from "../../lib/offline/useOffline";
import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader, PageLayout } from "../../lib/ui/shell";

type Producto = { id: number; nombre: string; tipo: string; precio_base: number };
type Catalogo = { mesa: string; negocio: string; demo_data: boolean; productos: Producto[] };

// One key per order being built: a retry after a lost response reuses it, so the server cannot double the cargos.
const nuevaClave = () => crypto.randomUUID();

function CatalogoMesero({ sesionId }: { sesionId: string }) {
  const [catalogo, setCatalogo] = useState<Catalogo>();
  const [intento, setIntento] = useState(0);
  const [errorCarga, setErrorCarga] = useState(false);
  const [cantidades, setCantidades] = useState<Record<number, number>>({});
  const [guardando, setGuardando] = useState(false);
  const [mesaCerrada, setMesaCerrada] = useState(false);
  const [errorPedido, setErrorPedido] = useState("");
  const [totalCuenta, setTotalCuenta] = useState<number>();
  const endpoint = `/sesiones/${encodeURIComponent(sesionId)}`;
  const claveRef = useRef(nuevaClave());
  const enVueloRef = useRef(false);
  const { online, pendientes, refrescar } = useOffline();

  useEffect(() => {
    const controller = new AbortController();
    api<Catalogo>(`${endpoint}/catalogo`, { signal: controller.signal })
      .then(setCatalogo)
      .catch(() => {
        if (!controller.signal.aborted) setErrorCarga(true);
      });
    return () => controller.abort();
  }, [endpoint, intento]);

  const totalPedido = catalogo?.productos.reduce(
    (total, producto) => total + (cantidades[producto.id] ?? 0) * producto.precio_base,
    0,
  ) ?? 0;
  const bloqueo = guardando || mesaCerrada;

  function ajustar(id: number, cambio: number) {
    setTotalCuenta(undefined);
    setCantidades((actuales) => ({
      ...actuales,
      [id]: Math.max(0, (actuales[id] ?? 0) + cambio),
    }));
  }

  async function confirmar() {
    if (!catalogo || bloqueo || enVueloRef.current) return;
    enVueloRef.current = true;
    const lineas = catalogo.productos
      .filter(({ id }) => cantidades[id] > 0)
      .map(({ id }) => ({ producto_id: id, cantidad: cantidades[id] }));
    if (lineas.length === 0) return;
    if (!navigator.onLine) {
      // No connection: keep the order (and its key) on the device; it replays in order when the network returns.
      await colaGlobal.enqueue({
        kind: "pedido",
        path: `${endpoint}/cargos`,
        body: JSON.stringify({ lineas }),
        idempotencyKey: claveRef.current,
      });
      claveRef.current = nuevaClave();
      setCantidades({});
      setTotalCuenta(undefined);
      await refrescar();
      enVueloRef.current = false;
      return;
    }
    setGuardando(true);
    setErrorPedido("");
    try {
      const cuenta = await api<{ total_cents: number }>(`${endpoint}/cargos`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "Idempotency-Key": claveRef.current },
        body: JSON.stringify({ lineas }),
      });
      setCantidades({});
      setTotalCuenta(cuenta.total_cents);
      claveRef.current = nuevaClave();
    } catch (error) {
      const estado = error instanceof Error ? /^(\d{3}) /.exec(error.message)?.[1] : undefined;
      if (estado === "409") {
        setMesaCerrada(true);
        setErrorPedido("La mesa ya no admite pedidos.");
      } else {
        setErrorPedido("No se pudo confirmar el pedido. Revisa la cuenta de la mesa antes de volver a intentarlo.");
      }
      // The server refused (4xx): nothing was written, so the next attempt is a new order.
      // A network failure or 5xx keeps the key so the retry cannot double the bill.
      if (estado && Number(estado) < 500) claveRef.current = nuevaClave();
    } finally {
      enVueloRef.current = false;
      setGuardando(false);
    }
  }

  return (
    <PageLayout
      recipe="flow"
      header={
        <PageHeader
          title={catalogo ? `Pedido · ${catalogo.mesa}` : "Pedido"}
          subtitle={catalogo?.negocio}
          actions={catalogo?.demo_data ? <DemoBadge /> : undefined}
        />
      }
    >
      {(!online || pendientes > 0) && (
        <p
          role="status"
          data-testid="banner-offline"
          className="mb-3 flex items-center gap-2 rounded-lg border border-line bg-warn px-4 py-2 text-sm font-semibold text-warn-ink"
        >
          <WifiSlash aria-hidden weight="bold" className="size-4 shrink-0" />
          <span>
            {online ? "Enviando pedidos en cola" : "Sin conexión"} ·{" "}
            {pendientes === 0
              ? "los pedidos se enviarán al volver"
              : pendientes === 1
                ? "1 pedido en cola"
                : `${pendientes} pedidos en cola`}
          </span>
        </p>
      )}
      {errorCarga ? (
        <Surface>
          <p role="alert">No se pudo cargar el menú de esta mesa.</p>
          <Button
            className="mt-4"
            onClick={() => {
              setErrorCarga(false);
              setIntento((actual) => actual + 1);
            }}
          >
            Reintentar
          </Button>
        </Surface>
      ) : !catalogo ? (
        <Surface><p role="status">Cargando menú…</p></Surface>
      ) : catalogo.productos.length === 0 ? (
        <Surface><p>No hay productos disponibles en esta mesa.</p></Surface>
      ) : (
        <>
          <Surface size="sm">
            <ul aria-label="Productos disponibles" className="grid gap-x-6 sm:grid-cols-2 lg:gap-x-8">
              {catalogo.productos.map((producto) => {
                const cantidad = cantidades[producto.id] ?? 0;
                return (
                  <li
                    key={producto.id}
                    className="flex items-center justify-between gap-2 border-t border-line px-2 py-3 lg:min-h-24 lg:px-4"
                  >
                    <div className="min-w-0">
                      <h3 className="font-semibold leading-tight lg:text-lg">{producto.nombre}</h3>
                      <p className="tnum mt-1 text-sm text-text-2 lg:text-base">{pesos(producto.precio_base)}</p>
                    </div>
                    <div className="flex shrink-0 items-center gap-1">
                      <Button
                        className="w-12 px-0!"
                        aria-label={`Quitar ${producto.nombre}`}
                        disabled={bloqueo || cantidad === 0}
                        onClick={() => ajustar(producto.id, -1)}
                      >
                        <Minus size={18} weight="bold" aria-hidden />
                      </Button>
                      <span
                        data-seleccionado={cantidad > 0}
                        className={`tnum min-w-[2ch] rounded-full px-2 py-0.5 text-center transition-colors ${
                          cantidad > 0 ? "bg-accent-soft font-semibold text-accent" : "text-text-2"
                        }`}
                        aria-label={`Cantidad de ${producto.nombre}`}
                      >
                        {cantidad}
                      </span>
                      <Button
                        className="w-12 px-0!"
                        aria-label={`Agregar ${producto.nombre}`}
                        disabled={bloqueo}
                        onClick={() => ajustar(producto.id, 1)}
                      >
                        <Plus size={18} weight="bold" aria-hidden />
                      </Button>
                    </div>
                  </li>
                );
              })}
            </ul>
          </Surface>

          <div className="sticky bottom-16 bg-bg pt-2 md:bottom-0">
            <div className="border-t border-line py-4">
              {errorPedido && <p role="alert" className="mb-3 text-sm text-bad">{errorPedido}</p>}
              {totalCuenta !== undefined && (
                <p role="status" className="tnum mb-3 text-sm text-ok">
                  {`Pedido confirmado. Cuenta de la mesa: ${pesos(totalCuenta)}`}
                </p>
              )}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-sm text-text-2">Total del pedido</p>
                  <output aria-label="Total del pedido" className="tnum text-xl leading-tight font-semibold lg:text-2xl">
                    {pesos(totalPedido)}
                  </output>
                </div>
                <Button
                  variant="primary"
                  disabled={bloqueo || !Object.values(cantidades).some((cantidad) => cantidad > 0)}
                  onClick={confirmar}
                >
                  {guardando ? "Confirmando…" : "Confirmar pedido"}
                </Button>
              </div>
            </div>
          </div>
        </>
      )}
    </PageLayout>
  );
}

export const route: FeatureRoute = {
  path: "/mesero/:sesionId",
  Component: ({ params }) => (
    <div className="lg:[&>div]:max-w-[1200px]">
      <CatalogoMesero key={params.sesionId} sesionId={params.sesionId} />
    </div>
  ),
  shell: "owner",
};
