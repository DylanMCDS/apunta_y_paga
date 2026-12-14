import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Cuenta = { total: number; propina: number; partes: Record<string, number>; negocio: string; lugar: string };

const SEL = "font-sans font-semibold !border-2 !border-text !text-text";
const UNSEL = "font-sans";
const PROPINAS = [0, 10, 15, 20];

type Modo = "partes_iguales" | "por_consumo" | "uno_paga" | "monto_libre";

/** "50.25" -> 5025 cents; null when it is not an amount. */
function centavos(texto: string): number | null {
  const t = texto.trim().replace(/^\$/, "");
  if (!/^\d+(\.\d{1,2})?$/.test(t)) return null;
  const [e, d = ""] = t.split(".");
  return Number(e) * 100 + Number(d.padEnd(2, "0"));
}

export function Cuenta({ sesionId }: { sesionId: string }) {
  const [propina, setPropina] = useState(10);
  const [modo, setModo] = useState<Modo>("partes_iguales");
  const [pagador, setPagador] = useState<string | null>(null); // "Yo pago todo": participant id
  const [libres, setLibres] = useState<Record<string, string>>({}); // "Monto libre": pesos typed per participant id
  const [ids, setIds] = useState<string[]>([]); // participants, learned from the first preview
  const [cuenta, setCuenta] = useState<Cuenta | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [previa, setPrevia] = useState<Cuenta | null>(null);

  // Who pays / how much each one types, as the API wants them. Persona 1 (the host) takes the remainder.
  const pagadorId = modo === "uno_paga" ? Number(pagador ?? ids[0]) : null;
  const montos: Record<string, number> = {};
  const invalidos = new Set<string>(); // typed but not an amount: never silently dropped
  if (modo === "monto_libre") {
    for (const id of ids.slice(1)) {
      const texto = libres[id] ?? "";
      if (!texto.trim()) continue; // blank stays optional
      const c = centavos(texto);
      if (c === null) invalidos.add(id);
      else if (c) montos[id] = c;
    }
  }
  const hayInvalidos = invalidos.size > 0;
  const sinParticipantes = modo !== "partes_iguales" && modo !== "por_consumo" && ids.length === 0; // payer list not known yet
  const extra =
    modo === "uno_paga" && pagadorId
      ? `&pagador_id=${pagadorId}`
      : modo === "monto_libre"
        ? `&montos=${Object.entries(montos).map(([k, v]) => `${k}:${v}`).join(",")}`
        : "";

  // Before the participants are known "Yo pago todo" cannot name a payer: preview the equal split to learn them.
  // Live amounts for the chosen split and tip (debounced; silent if it fails).
  useEffect(() => {
    if (cuenta) return;
    let stale = false;
    const t = setTimeout(() => {
      api<Cuenta>(`/sesiones/${encodeURIComponent(sesionId)}/cuenta?propina_pct=${propina}&modo=${modo === "uno_paga" && !pagadorId ? "partes_iguales" : modo}${extra}`)
        .then((c) => {
          if (stale) return;
          setPrevia(c);
          setIds((prev) => (prev.length ? prev : Object.keys(c.partes ?? {})));
        })
        .catch(() => !stale && setPrevia(null));
    }, 150);
    return () => {
      stale = true;
      clearTimeout(t);
    };
  }, [sesionId, propina, modo, extra, cuenta]);

  async function pedir() {
    if (hayInvalidos || sinParticipantes) return;
    setBusy(true);
    setError(null);
    try {
      setCuenta(
        await api<Cuenta>(`/sesiones/${encodeURIComponent(sesionId)}/pedir-cuenta`, {
          method: "POST",
          body: JSON.stringify({
            propina_pct: propina,
            ...(modo === "partes_iguales" ? {} : { modo }),
            ...(modo === "uno_paga" ? { pagador_id: pagadorId } : {}),
            ...(modo === "monto_libre" ? { montos } : {}),
          }),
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
            <p className="tnum mt-2 text-2xl font-semibold leading-none text-accent" data-testid="previa-total">{pesos(previa.total + previa.propina)}</p>
            <p className="mt-3 text-text-2">
              Consumo {pesos(previa.total)} · Propina {pesos(previa.propina)}
              {Object.keys(previa.partes).length > 0 && ` · ${Object.keys(previa.partes).length} personas`}
            </p>
            <ul className="mt-4 flex flex-col gap-2" aria-label="Monto por persona (previa)">
              {Object.entries(previa.partes).map(([id, monto], i) => (
                <li key={id} className="flex items-center justify-between border-t border-line pt-2">
                  <span>Persona {i + 1}</span>
                  <span className="tnum font-semibold">{hayInvalidos ? "—" : pesos(monto)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
        <SectionHeader title="División" />
        <div className="flex flex-wrap gap-2" role="group" aria-label="División">
          <Button variant="secondary" size="sm" className={modo === "partes_iguales" ? SEL : UNSEL} aria-pressed={modo === "partes_iguales"} onClick={() => setModo("partes_iguales")}>
            Partes iguales
          </Button>
          <Button variant="secondary" size="sm" className={modo === "por_consumo" ? SEL : UNSEL} aria-pressed={modo === "por_consumo"} onClick={() => setModo("por_consumo")}>
            Por consumo
          </Button>
          <Button variant="secondary" size="sm" className={modo === "uno_paga" ? SEL : UNSEL} aria-pressed={modo === "uno_paga"} onClick={() => setModo("uno_paga")}>
            Yo pago todo
          </Button>
          <Button variant="secondary" size="sm" className={modo === "monto_libre" ? SEL : UNSEL} aria-pressed={modo === "monto_libre"} onClick={() => setModo("monto_libre")}>
            Monto libre
          </Button>
        </div>
        {modo === "uno_paga" && ids.length > 0 && (
          <label className="mt-3 flex items-center justify-between gap-3 text-text-2">
            Quién paga
            <select
              className="h-11 rounded-[var(--radius-md)] border border-line bg-surface px-3 text-text"
              value={String(pagadorId ?? ids[0])}
              onChange={(e) => setPagador(e.target.value)}
            >
              {ids.map((id, i) => (
                <option key={id} value={id}>
                  Persona {i + 1}
                </option>
              ))}
            </select>
          </label>
        )}
        {modo === "monto_libre" && ids.length > 1 && (
          <div className="mt-3 flex flex-col gap-2">
            {ids.slice(1).map((id, i) => (
              <div key={id}>
                <label className="flex items-center justify-between gap-3 text-text-2">
                  Monto de Persona {i + 2}
                  <input
                    inputMode="decimal"
                    placeholder="0.00"
                    aria-invalid={invalidos.has(id)}
                    aria-describedby={invalidos.has(id) ? `err-${id}` : undefined}
                    className={`tnum h-11 w-32 rounded-[var(--radius-md)] border bg-surface px-3 text-right text-text ${invalidos.has(id) ? "border-2 border-[var(--bad)]" : "border-line"}`}
                    value={libres[id] ?? ""}
                    onChange={(e) => setLibres({ ...libres, [id]: e.target.value })}
                  />
                </label>
                {invalidos.has(id) && (
                  <p id={`err-${id}`} role="alert" className="mt-1 text-right text-sm font-semibold text-[var(--bad)]">
                    Error: escribe un monto válido, por ejemplo 50.25.
                  </p>
                )}
              </div>
            ))}
            <p className="text-sm text-text-2">Persona 1 paga lo que falta.</p>
          </div>
        )}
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
          <Button className="mt-4 w-full" variant="primary" disabled={busy || hayInvalidos || sinParticipantes} onClick={pedir}>
            Pedir la cuenta
          </Button>
        )}
        {error && <p role="alert" className="mt-3 text-text-2">{error}</p>}
      </Surface>
      )}
      {cuenta && (
        <Surface className="!p-8 sm:!p-10">
          <SectionHeader title="Tu cuenta" aside={<Chip tone="neutral">Pedida</Chip>} />
          <p className="tnum mt-6 text-2xl font-semibold leading-none text-accent" data-testid="total">{pesos(cuenta.total + cuenta.propina)}</p>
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
