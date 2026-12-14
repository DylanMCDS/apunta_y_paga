import { useEffect, useState } from "react";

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

/** Owner table actions (APY-077): free, move, merge and resolve a dispute. Each one is a POST on the session. */
export function MesaAcciones({ sesionId }: { sesionId: string }) {
  const [mesas, setMesas] = useState<MesaMapa[]>([]);
  const [libre, setLibre] = useState(false);
  const [aviso, setAviso] = useState<string | null>(null);
  const [error, setError] = useState(false);
  const [lugar, setLugar] = useState("");
  const [otra, setOtra] = useState("");
  const [resolucion, setResolucion] = useState<Resolucion | null>(null);

  useEffect(() => {
    api<{ mesas?: MesaMapa[] }>("/negocio/mapa")
      .then((m) => setMesas(Array.isArray(m.mesas) ? m.mesas : []))
      .catch(() => {});
  }, []);

  const actual = mesas.find((m) => String(m.sesion_id) === sesionId);
  const destinos = mesas.filter((m) => m.sesion_id == null); // free tables
  const otras = mesas.filter((m) => m.sesion_id != null && String(m.sesion_id) !== sesionId);

  const enviar = (ruta: string, body: unknown, ok: () => void) => {
    setError(false);
    api(`/sesiones/${sesionId}/${ruta}`, { method: "POST", body: body === undefined ? undefined : JSON.stringify(body) })
      .then(ok)
      .catch(() => setError(true));
  };

  return (
    <PageLayout
      recipe="detail"
      header={
        <PageHeader
          title={actual ? `Acciones de ${actual.nombre}` : "Acciones de la mesa"}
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
        {actual && !libre && <p className="tnum mt-3 text-lg font-semibold">{pesos(actual.total_cents ?? 0)}</p>}
        <Button
          className="mt-4"
          disabled={libre}
          onClick={() => enviar("liberar", undefined, () => (setLibre(true), setAviso("Mesa liberada.")))}
        >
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
        <Button className="mt-2" disabled={lugar === ""} onClick={() => enviar("mover", { lugar_id: Number(lugar) }, () => setAviso("Cuenta movida."))}>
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
        <Button className="mt-2" disabled={otra === ""} onClick={() => enviar("unir", { sesion_id: Number(otra) }, () => setAviso("Cuentas unidas."))}>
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
          disabled={resolucion === null}
          onClick={() => resolucion && enviar("resolver", { resolucion }, () => setAviso("Disputa resuelta."))}
        >
          Resolver disputa
        </Button>
      </Surface>
    </PageLayout>
  );
}
