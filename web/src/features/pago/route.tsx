import type { FeatureRoute } from "../../lib/ui";
import { Pago } from "./Pago";

// /pago/:sesion?participante=41&link=URL&qr=URL&qr_demo=1&demo=1
// The amount, business and cobro method come from the API (GET /sesiones/{id}/mi-cobro and /ticket).
function PagoRoute({ params }: { params: Record<string, string> }) {
  const q = new URLSearchParams(typeof location === "undefined" ? "" : location.search);
  return (
    <Pago
      sesionId={params.sesion}
      participanteId={q.get("participante") ?? undefined}
      qrUrl={q.get("qr") ?? undefined}
      linkUrl={q.get("link") ?? undefined}
      qrDemo={q.get("qr_demo") === "1"}
      demo={q.get("demo") === "1"}
    />
  );
}

export const route: FeatureRoute = { path: "/pago/:sesion", Component: PagoRoute, shell: "guest" };
