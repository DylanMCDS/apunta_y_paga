import { useState } from "react";

import { Button, SectionHeader, Surface, pesos } from "../../lib/ui";
import type { MesaCtx, MesaTab } from "../../lib/ui/slots";
import { Cuenta } from "./Cuenta";

/** Quick equal-split reference, kept under the real flow for a fast mental check. */
function Referencia({ total }: { total: number }) {
  const [personas, setPersonas] = useState(2);
  const base = Math.floor(total / personas);
  const resto = total - base * personas;
  return (
    <Surface>
      <SectionHeader title="Dividir en partes iguales" />
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="text-text-2">Personas</span>
        <div className="flex items-center gap-3">
          <Button variant="secondary" aria-label="Menos personas" disabled={personas <= 2} onClick={() => setPersonas(personas - 1)}>
            −
          </Button>
          <span data-testid="personas" className="tnum w-8 text-center text-lg font-semibold">
            {personas}
          </span>
          <Button variant="secondary" aria-label="Más personas" disabled={personas >= 12} onClick={() => setPersonas(personas + 1)}>
            +
          </Button>
        </div>
      </div>
      <p className="mt-6 text-text-2">Cada quien paga</p>
      <p data-testid="parte" className="tnum text-xl font-semibold">
        {pesos(base)}
      </p>
      {resto > 0 && (
        <p data-testid="resto" className="mt-1 text-sm text-text-2">
          {resto === 1 ? "Una persona paga" : `${resto} personas pagan`} {pesos(base + 1)} para cubrir los centavos sobrantes.
        </p>
      )}
      <p className="mt-3 text-xs text-text-2">Cálculo de referencia sobre {pesos(total)}, sin propina.</p>
    </Surface>
  );
}

/** "Dividir": the real split-and-tip flow (APY-013) for this session, plus the quick reference. */
function Dividir({ sesionId, total_cents }: MesaCtx) {
  return (
    <div className="flex flex-col gap-4">
      {/* Cuenta draws its own page layout: here it takes the table page's column and the page header already says where we are */}
      {sesionId != null && (
        <div className="[&>div]:!max-w-none [&>div]:!p-0 [&>div]:w-full [&>div>div:first-child]:hidden">
          <Cuenta sesionId={String(sesionId)} />
        </div>
      )}
      <details className="group">
        <summary className="cursor-pointer text-sm font-semibold text-text-2">Cálculo rápido sin propina</summary>
        <div className="mt-3">
          <Referencia total={total_cents} />
        </div>
      </details>
    </div>
  );
}

export const mesaTab: MesaTab = { id: "dividir", label: "Dividir", order: 20, Component: Dividir };
