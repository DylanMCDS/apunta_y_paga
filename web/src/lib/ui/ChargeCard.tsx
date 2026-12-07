import { CheckCircle } from "@phosphor-icons/react";

import { Button, Chip, SectionHeader, Surface } from "./kit";
import { pesos } from "./money";

export type Parte = { nombre: string; monto_cents: number; estado: "pendiente" | "enviado" | "pagado" };

/** The charge card: who pays what at one table, and the one primary action. Shared by the map panel and Cobrar. */
export function ChargeCard({
  mesa,
  partes,
  total_cents,
  nota,
  onCobrar,
  size = "md",
}: {
  mesa: string;
  partes: Parte[];
  total_cents: number;
  nota?: string;
  onCobrar?: () => void;
  size?: "sm" | "md";
}) {
  const pendientes = partes.filter((p) => p.estado !== "pagado").length;
  return (
    <Surface size={size}>
      <SectionHeader title={mesa} aside={<span className="tnum text-2xl font-semibold text-text">{pesos(total_cents)}</span>} size={size} />
      {nota && <p className="mt-1 text-sm text-text-2">{nota}</p>}
      <ul className="mt-4 divide-y divide-line border-y border-line">
        {partes.map((p) => (
          <li key={p.nombre} className="flex items-center justify-between gap-3 py-3">
            <span className="font-medium">{p.nombre}</span>
            <span className="flex items-center gap-3">
              {p.estado === "pagado" ? (
                <Chip tone="ok" size="sm">
                  <CheckCircle size={14} weight="bold" /> Pagado · CoDi
                </Chip>
              ) : p.estado === "enviado" ? (
                <Chip tone="accent" size="sm">
                  Enviado al banco
                </Chip>
              ) : null}
              <span className="tnum">{pesos(p.monto_cents)}</span>
            </span>
          </li>
        ))}
      </ul>
      <Button variant="primary" className="mt-4 w-full" disabled={pendientes === 0} onClick={onCobrar}>
        {pendientes === 0 ? "Mesa liquidada" : `Cobrar a todos · CoDi`}
      </Button>
      <p className="mt-2 text-center text-xs text-text-2">Llega a la app del banco de cada quien. Sin comisión.</p>
    </Surface>
  );
}
