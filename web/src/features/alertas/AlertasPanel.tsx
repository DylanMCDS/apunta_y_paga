import { BellRinging } from "@phosphor-icons/react";
import { useCallback, useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, SectionHeader, Surface } from "../../lib/ui";

/** `para_mi`: the server marks alerts for tables assigned to the logged-in staff member (or unassigned ones). Absent = unknown. */
type Alerta = { id: number; sesion_id: number; tipo: string; creada_en: string; atendida_en: string | null; para_mi?: boolean };

/** "hace 12 min": elapsed time of an alert; under a minute reads "ahora". */
function hace(creada: string, ahora = Date.now()): string {
  const t = Date.parse(creada.endsWith("Z") || creada.includes("+") ? creada : `${creada}Z`);
  if (Number.isNaN(t)) return "";
  const min = Math.max(0, Math.floor((ahora - t) / 60000));
  if (min < 1) return "ahora";
  if (min < 60) return `hace ${min} min`;
  return `hace ${Math.floor(min / 60)} h`;
}

const TEXTO: Record<string, string> = {
  llamar_mesero: "llama al mesero",
  pidio_cuenta_sin_pagar: "pidió la cuenta y no ha pagado",
  paginas_cerradas_con_saldo: "cerró la página con saldo",
  sin_actividad_con_saldo: "sin actividad con saldo",
  limite_consumo: "pasó el límite de consumo",
};

const POLL_MS = 5000;

/**
 * Live alerts under the owner map (APY-077). Polls GET /alertas (that call also runs the server's lazy alert scan);
 * no socket of its own, so the map page keeps its single realtime connection. A new alert vibrates the phone.
 */
export function AlertasPanel(_props: { mesa: unknown }) {
  const [alertas, setAlertas] = useState<Alerta[]>([]);
  const [fallo, setFallo] = useState(false);
  const [nombres, setNombres] = useState<Record<number, string>>({});
  const conocidas = useRef<Set<number> | null>(null);

  const cargar = useCallback(() => {
    api<{ mesas?: { nombre: string; sesion_id: number | null }[] }>("/negocio/mapa")
      .then((m) => {
        const nombres: Record<number, string> = {};
        for (const x of m.mesas ?? []) if (x.sesion_id != null) nombres[x.sesion_id] = x.nombre;
        setNombres(nombres);
      })
      .catch(() => {});
    api<Alerta[]>("/alertas")
      .then((lista) => {
        const a = Array.isArray(lista) ? lista : [];
        const abiertas = a.filter((x) => x.atendida_en == null);
        const previas = conocidas.current;
        // Only alerts for my own tables buzz this phone (para_mi === false is another waiter's table).
        const nuevas = previas !== null && abiertas.some((x) => !previas.has(x.id) && x.para_mi !== false);
        conocidas.current = new Set(abiertas.map((x) => x.id));
        if (nuevas && typeof navigator !== "undefined" && typeof navigator.vibrate === "function") navigator.vibrate([200, 100, 200]);
        setAlertas(a);
        setFallo(false);
      })
      .catch(() => setFallo(true));
  }, []);

  // Not on mount: the map page's own fetch sequence is fixed (Mapa tests), so the first read waits a beat.
  useEffect(() => {
    const first = setTimeout(cargar, 1500);
    const poll = setInterval(cargar, POLL_MS);
    return () => {
      clearTimeout(first);
      clearInterval(poll);
    };
  }, [cargar]);

  const atender = (id: number) => {
    api(`/alertas/${id}/atender`, { method: "POST" })
      .then(cargar)
      .catch(() => setFallo(true));
  };

  const abiertas = alertas.filter((a) => a.atendida_en == null);
  return (
    <Surface size="sm">
      <SectionHeader title="Alertas" size="sm" />
      {fallo && <p className="mt-2 text-sm text-text-2">No pudimos cargar las alertas.</p>}
      {abiertas.length === 0 && !fallo && <p className="mt-2 text-sm text-text-2">Sin alertas por ahora.</p>}
      <ul className="mt-2 flex flex-col gap-2">
        {abiertas.map((a) => (
          <li key={a.id} className="flex items-center justify-between gap-3">
            <span className="flex items-start gap-2 text-sm">
              <BellRinging size={20} className="mt-0.5 shrink-0" aria-hidden />
              <span className="flex flex-col">
                <span>
                  {nombres[a.sesion_id] ?? `Cuenta ${a.sesion_id}`} {TEXTO[a.tipo] ?? a.tipo}
                </span>
                <span className="tnum whitespace-nowrap text-text-2">{hace(a.creada_en)}</span>
              </span>
            </span>
            <Button size="sm" onClick={() => atender(a.id)}>
              Atender
            </Button>
          </li>
        ))}
      </ul>
    </Surface>
  );
}
