import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Resolucion = "cobrar" | "condonar" | "perdida";
const RESOLUCIONES: { valor: Resolucion; label: string }[] = [
  { valor: "cobrar", label: "Cobrar" },
  { valor: "condonar", label: "Condonar" },
  { valor: "perdida", label: "Pérdida" },
];
const FIELD = "h-11 w-full rounded-[var(--radius-sm)] border border-line bg-surface px-3 text-base";

type MesaMapa = { lugar_id: number; nombre: string; sesion_id: number | null; total_cents?: number; estado?: string };

/**
 * Owner table actions (APY-077): free, move, merge and resolve a dispute. Each one is a POST on the session; after it
 * the map is read again, so the header, the balance and the target lists follow the server (a freed table reads gray/libre).
 */
export function MesaAcciones({ sesionId }: { sesionId: string }) {
  const [mesas, setMesas] = useState<MesaMapa[]>([]);
  const [visto, setVisto] = useState<MesaMapa | null>(null); // the table of this session as last seen on the map
  const [aviso, setAviso] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const [enviando, setEnviando] = useState(false);
  const [lugar, setLugar] = useState("");
  const [otra, setOtra] = useState("");
  const [resolucion, setResolucion] = useState<Resolucion | null>(null);
  const enVuelo = useRef(false);

  const cargar = useCallback(() => {
    api<{ mesas?: MesaMapa[] }>("/negocio/mapa")
      .then((m) => {
        const lista = Array.isArray(m.mesas) ? m.mesas : [];
        setMesas(lista);
        const actual = lista.find((x) => String(x.sesion_id) === sesionId);
        if (actual) setVisto(actual);
      })
      .catch(() => {});
  }, [sesionId]);
  useEffect(cargar, [cargar]);

  const actual = mesas.find((m) => String(m.sesion_id) === sesionId);
  const libre = visto !== null && actual === undefined; // the session left the live map: the table is free again
  const destinos = mesas.filter((m) => m.sesion_id == null); // free tables
  const otras = mesas.filter((m) => m.sesion_id != null && String(m.sesion_id) !== sesionId);

  const enviar = (ruta: string, body: unknown, mensaje: string) => {
    if (enVuelo.current) return; // one action at a time: a second tap never overlaps the first
    enVuelo.current = true;
    setEnviando(true);
    setError(false);
    api(`/sesiones/${sesionId}/${ruta}`, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) })
      .then(() => {
        setAviso(mensaje);
        setLugar("");
        setOtra("");
        cargar();
      })
      .catch(() => setError(true))
      .finally(() => {
        enVuelo.current = false;
        setEnviando(false);
      });
  };

  const mesa = actual ?? visto;
  return (
    <PageLayout
      recipe="detail"
      header={
        <PageHeader
          title={mesa ? `Acciones de ${mesa.nombre}` : "Acciones de la mesa"}
          actions={
            <a href="/negocio" className="text-sm font-semibold text-text-2 underline underline-offset-4">
              Volver al mapa
            </a>
          }
        />
      }
    >
      <Surface>
        <SectionHeader title="Estado" aside={libre ? <Chip>Mesa libre</Chip> : undefined} />
        {actual && <p className="tnum mt-3 text-lg font-semibold">{pesos(actual.total_cents ?? 0)}</p>}
        <Button className="mt-4" disabled={libre || enviando} onClick={() => enviar("liberar", undefined, "Mesa liberada.")}>
          Liberar mesa
        </Button>
        {aviso && <p className="mt-3 text-sm text-text-2">{aviso}</p>}
        {error && (
          <p role="alert" className="mt-3 text-sm">
            No se pudo completar la acción. Intenta de nuevo.
          </p>
        )}
      </Surface>
      <Surface>
        <SectionHeader title="Mover o unir" />
        <label className="mt-4 block text-sm text-text-2">
          Mover a una mesa libre
          <select className={FIELD} value={lugar} onChange={(e) => setLugar(e.target.value)}>
            <option value="">Elige una mesa</option>
            {destinos.map((m) => (
              <option key={m.lugar_id} value={m.lugar_id}>
                {m.nombre}
              </option>
            ))}
          </select>
        </label>
        <Button className="mt-2" disabled={lugar === "" || libre || enviando} onClick={() => enviar("mover", { lugar_id: Number(lugar) }, "Cuenta movida.")}>
          Mover
        </Button>
        <label className="mt-4 block text-sm text-text-2">
          Unir con la cuenta de
          <select className={FIELD} value={otra} onChange={(e) => setOtra(e.target.value)}>
            <option value="">Elige una mesa</option>
            {otras.map((m) => (
              <option key={m.lugar_id} value={m.sesion_id as number}>
                {m.nombre}
              </option>
            ))}
          </select>
        </label>
        <Button className="mt-2" disabled={otra === "" || libre || enviando} onClick={() => enviar("unir", { sesion_id: Number(otra) }, "Cuentas unidas.")}>
          Unir
        </Button>
      </Surface>
      <Surface>
        <SectionHeader title="Disputa" />
        <div role="radiogroup" aria-label="Resolución" className="mt-4 flex flex-col gap-2">
          {RESOLUCIONES.map((r) => (
            <label key={r.valor} className="flex items-center gap-3 text-base">
              <input type="radio" name="resolucion" className="accent-accent" checked={resolucion === r.valor} onChange={() => setResolucion(r.valor)} />
              {r.label}
            </label>
          ))}
        </div>
        <Button
          variant="primary"
          className="mt-4"
          disabled={resolucion === null || libre || enviando}
          onClick={() => resolucion && enviar("resolver", { resolucion }, "Disputa resuelta.")}
        >
          Resolver disputa
        </Button>
      </Surface>
    </PageLayout>
  );
}
