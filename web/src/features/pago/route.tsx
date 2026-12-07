import type { FeatureRoute } from "../../lib/ui";
import { Pago } from "./Pago";

// /pago/:sesion?monto=10120&negocio=El%20Fog%C3%B3n&metodo=codi_qr&qr=URL&link=URL&qr_demo=1&demo=1
function PagoRoute({ params }: { params: Record<string, string> }) {
  const q = new URLSearchParams(typeof location === "undefined" ? "" : location.search);
  const monto = Number(q.get("monto"));
  return (
    <Pago
      sesionId={params.sesion}
      monto={q.get("monto") && Number.isInteger(monto) ? monto : undefined}
      negocio={q.get("negocio") ?? undefined}
      metodo={q.get("metodo") ?? undefined}
      qrUrl={q.get("qr") ?? undefined}
      linkUrl={q.get("link") ?? undefined}
      qrDemo={q.get("qr_demo") === "1"}
      demo={q.get("demo") === "1"}
    />
  );
}

export const route: FeatureRoute = { path: "/pago/:sesion", Component: PagoRoute, shell: "guest" };
