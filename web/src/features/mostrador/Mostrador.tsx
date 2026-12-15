import { useEffect, useRef, useState } from "react";

import { Button, ChargeCard, Chip, SectionHeader, Surface, type Parte } from "../../lib/ui";
import { useFila, type Turno } from "./fila";

type Qr = { qr_token: string; codigo: string; expira_en_s: number };
type Cobro = { monto: number; estado: string };

const parteDe = (t: Turno, c: Cobro): Parte => ({
  nombre: t.nombre,
  monto_cents: c.monto,
  estado: c.estado === "PAGADO" ? "pagado" : "enviado",
});

/** Staff counter: live queue with a "Cobrar" per turn, plus the rotating dynamic QR code. */
export function Mostrador({ negocioId }: { negocioId: number | null }) {
  const fila = useFila(negocioId);
  const [qr, setQr] = useState<Qr | null>(null);
  const [cobro, setCobro] = useState<{ turno: Turno; partes: Parte[] } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const enCurso = useRef(new Set<number>());

  useEffect(() => {
    let alive = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const rotate = async () => {
      let wait = 20;
      try {
        const res = await fetch("/api/negocio/mostrador/qr");
        if (res.ok) {
          const next = (await res.json()) as Qr;
          if (alive) setQr(next);
          wait = Math.max(next.expira_en_s, 2);
        }
      } catch {
        /* retry */
      }
      if (alive) timer = setTimeout(rotate, wait * 1000);
    };
    void rotate();
    return () => {
      alive = false;
      clearTimeout(timer);
    };
  }, []);

  const cobrar = async (turno: Turno) => {
    if (enCurso.current.has(turno.sesion_id)) return;
    enCurso.current.add(turno.sesion_id);
    setError(null);
    try {
      const res = await fetch(`/api/negocio/fila/${turno.sesion_id}/cobrar`, { method: "POST" });
      if (!res.ok) throw new Error("cobro");
      const { cobros } = (await res.json()) as { cobros: Cobro[] };
      setCobro({ turno, partes: cobros.map((c) => parteDe(turno, c)) });
    } catch {
      setError("No se pudo cobrar. Intenta de nuevo.");
    } finally {
      enCurso.current.delete(turno.sesion_id);
    }
  };

  return (
    <section aria-label="Fila del mostrador" className="grid gap-6 lg:grid-cols-[1fr_20rem]">
      <Surface>
        <SectionHeader title="Fila" aside={fila ? `${fila.length} en espera` : undefined} />
        {fila && fila.length === 0 ? (
          <p className="mt-4 text-text-2">Nadie en la fila</p>
        ) : (
          <ul className="mt-4 divide-y divide-line border-y border-line">
            {(fila ?? []).map((t) => (
              <li key={t.sesion_id} className="flex items-center justify-between gap-3 py-3">
                <span className="flex items-center gap-3">
                  <span className="tnum w-8 text-text-2">#{t.posicion}</span>
                  <span className="font-medium">{t.nombre}</span>
                  {t.listo && (
                    <Chip tone="ok" size="sm">
                      Listo
                    </Chip>
                  )}
                </span>
                <Button variant="primary" size="sm" onClick={() => void cobrar(t)}>
                  Cobrar
                </Button>
              </li>
            ))}
          </ul>
        )}
        {error && (
          <p role="alert" className="mt-3 text-sm text-danger">
            {error}
          </p>
        )}
      </Surface>
      <div className="grid content-start gap-6">
        <Surface size="sm">
          <SectionHeader title="Código del mostrador" size="sm" />
          <p className="tnum mt-3 text-3xl font-semibold tracking-widest">{qr?.codigo ?? "…"}</p>
          <p className="mt-1 text-xs text-text-2">Cambia cada {qr?.expira_en_s ?? 20} s. Muéstralo al cliente.</p>
        </Surface>
        {cobro && (
          <ChargeCard
            size="sm"
            mesa={cobro.turno.nombre}
            partes={cobro.partes}
            total_cents={cobro.partes.reduce((s, p) => s + p.monto_cents, 0)}
          />
        )}
      </div>
    </section>
  );
}
