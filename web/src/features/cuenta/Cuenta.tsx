import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Cuenta = { total: number; propina: number; partes: Record<string, number>; negocio: string; lugar: string };

const SEL = "font-sans font-semibold !border-2 !border-text !text-text";
const UNSEL = "font-sans";
const PROPINAS = [0, 10, 15, 20];

export function Cuenta({ sesionId }: { sesionId: string }) {
  const [propina, setPropina] = useState(10);
  const [modo, setModo] = useState<"partes_iguales" | "por_consumo">("partes_iguales");
  const [cuenta, setCuenta] = useState<Cuenta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [previa, setPrevia] = useState<Cuenta | null>(null);

  // Live amounts for the chosen split and tip (debounced; silent if it fails).
  useEffect(() => {
    if (cuenta) return;
    let stale = false;
    const t = setTimeout(() => {
      api<Cuenta>(`/sesiones/${encodeURIComponent(sesionId)}/cuenta?propina_pct=${propina}&modo=${modo}`)
        .then((c) => !stale && setPrevia(c))
        .catch(() => !stale && setPrevia(null));
    }, 150);
    return () => {
      stale = true;
      clearTimeout(t);
    };
  }, [sesionId, propina, modo, cuenta]);

  async function pedir() {
    setBusy(true);
    setError(null);
    try {
      setCuenta(
        await api<Cuenta>(`/sesiones/${encodeURIComponent(sesionId)}/pedir-cuenta`, {
          method: "POST",
          body: JSON.stringify({ propina_pct: propina, ...(modo === "por_consumo" ? { modo } : {}) }),
        }),
      );
    } catch (e) {
      setError(String(e).includes("409") ? "La cuenta ya fue pedida." : "No pudimos pedir la cuenta. Intenta de nuevo.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <PageLayout recipe="flow" header={<PageHeader title={cuenta ? `${cuenta.lugar} · ${cuenta.negocio}` : "Pedir la cuenta"} subtitle={cuenta ? "Cuenta pedida. Tu mesero ya la sabe." : "Elige cómo dividir y la propina."} actions={<DemoBadge />} />}>
      {!cuenta && (
      <Surface>
        {previa && previa.total > 0 && (
          <div className="mb-6">
            <p className="text-text-2">Total con propina</p>
            <p className="tnum mt-2 text-4xl font-semibold leading-none text-accent" data-testid="previa-total">{pesos(previa.total + previa.propina)}</p>
            <p className="mt-3 text-text-2">
              Consumo {pesos(previa.total)} · Propina {pesos(previa.propina)}
              {Object.keys(previa.partes).length > 0 && ` · ${Object.keys(previa.partes).length} personas`}
            </p>
            <ul className="mt-4 flex flex-col gap-2" aria-label="Monto por persona (previa)">
              {Object.entries(previa.partes).map(([id, monto], i) => (
                <li key={id} className="flex items-center justify-between border-t border-line pt-2">
                  <span>Persona {i + 1}</span>
                  <span className="tnum font-semibold">{pesos(monto)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <SectionHeader title="División" />
        <div className="flex gap-2" role="group" aria-label="División">
          <Button variant="secondary" size="sm" className={modo === "partes_iguales" ? SEL : UNSEL} aria-pressed={modo === "partes_iguales"} onClick={() => setModo("partes_iguales")}>
            Partes iguales
          </Button>
          <Button variant="secondary" size="sm" className={modo === "por_consumo" ? SEL : UNSEL} aria-pressed={modo === "por_consumo"} onClick={() => setModo("por_consumo")}>
            Por consumo
          </Button>
        </div>
        <div className="mt-4">
          <SectionHeader title="Propina" />
        </div>
        <div className="flex flex-wrap gap-2" role="group" aria-label="Propina">
          {PROPINAS.map((p) => (
            <Button key={p} size="sm" variant="secondary" className={propina === p ? SEL : UNSEL} aria-pressed={propina === p} aria-disabled={!!cuenta} onClick={() => !cuenta && setPropina(p)}>
              {p}%
            </Button>
          ))}
        </div>
        {!cuenta && (
          <Button className="mt-4 w-full" variant="primary" disabled={busy} onClick={pedir}>
            Pedir la cuenta
          </Button>
        )}
        {error && <p role="alert" className="mt-3 text-text-2">{error}</p>}
      </Surface>
      )}
      {cuenta && (
        <Surface className="!p-8 sm:!p-10">
          <SectionHeader title="Tu cuenta" aside={<Chip tone="neutral">Pedida</Chip>} />
          <p className="tnum mt-6 text-4xl font-semibold leading-none text-accent" data-testid="total">{pesos(cuenta.total + cuenta.propina)}</p>
          <p className="mt-4 text-text-2">
            Consumo {pesos(cuenta.total)} · Propina {pesos(cuenta.propina)}
          </p>
          <ul className="mt-8 flex flex-col gap-3" aria-label="Monto por persona">
            {Object.entries(cuenta.partes).map(([id, monto], i) => (
              <li key={id} className="flex items-center justify-between border-t border-line pt-4">
                <span>Persona {i + 1}</span>
                <span className="tnum font-semibold" data-testid="parte">{pesos(monto)}</span>
              </li>
            ))}
          </ul>
        </Surface>
      )}
    </PageLayout>
  );
}
