import { SectionHeader, Surface, pesos } from "../../lib/ui";
import type { CobroMesa, MesaCtx, MesaTab } from "../../lib/ui/slots";

const ESTADO_COBRO: Record<string, string> = {
  PAGADO: "Pagado. ¡Gracias!",
  FALLIDO: "No se pudo cobrar. Avisa al mesero para reintentar.",
  RECHAZADO: "El banco rechazó el pago. Avisa al mesero para reintentar.",
  ERROR: "No se pudo cobrar. Avisa al mesero para reintentar.",
  EXPIRADO: "El cobro expiró. Avisa al mesero para generar otro.",
  CANCELADO: "El cobro se canceló. Avisa al mesero si aún quieres pagar.",
};

const COBRO_ABIERTO = ["CREADO", "ENVIADO", "PENDIENTE"];

function textoCobro(cobro: CobroMesa): string {
  if (COBRO_ABIERTO.includes(cobro.estado)) {
    if (cobro.metodo === "codi_push") return "Enviado a tu celular: apruébalo en tu app del banco.";
    return "Pídele al mesero tu código QR, enlace de pago o cobro en efectivo: aquí verás cuando quede pagado.";
  }
  return ESTADO_COBRO[cobro.estado] ?? `Estado del cobro: ${cobro.estado}.`;
}

/** "Pagar": the customer's own charge, with the link to the payment page (/pago/:sesion). */
function Pagar({ sesionId, participanteId, total_cents, cobro }: MesaCtx) {
  const href = sesionId == null ? null : `/pago/${sesionId}${participanteId != null ? `?participante=${participanteId}` : ""}`;
  return (
    <Surface>
      <SectionHeader title="Pagar con CoDi" />
      {cobro ? (
        <>
          <p className="mt-4 text-text-2">Tu cobro</p>
          <p data-testid="cobro" className="tnum text-xl font-semibold">
            {pesos(cobro.monto_cents)}
          </p>
          <p className="mt-4">{textoCobro(cobro)}</p>
        </>
      ) : (
        <>
          <p className="mt-4 text-text-2">Total de tu cuenta</p>
          <p className="tnum text-xl font-semibold">{pesos(total_cents)}</p>
          <p className="mt-4">Pide la cuenta al mesero: te llega el cobro por CoDi a tu celular y aquí verás cuando quede pagada.</p>
        </>
      )}
      {href && (
        <a
          href={href}
          className="mt-5 inline-flex h-12 w-full items-center justify-center rounded-full bg-accent px-6 text-base font-semibold text-accent-ink hover:opacity-90 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          Ir a pagar
        </a>
      )}
    </Surface>
  );
}

export const mesaTab: MesaTab = { id: "pagar", label: "Pagar", order: 40, Component: Pagar };
