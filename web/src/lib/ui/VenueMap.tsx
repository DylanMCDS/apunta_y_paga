import { lazy, Suspense, useEffect, useState } from "react";

import { VenueMapStill, type MesaEnMapa } from "./VenueMapStill";

export { ESTADO_LABEL, ESTADO_VAR, estadoDeSesion, VenueMapStill, type EstadoMesa, type MesaEnMapa } from "./VenueMapStill";

const VenueStage = lazy(() => import("./VenueStage").then((m) => ({ default: m.VenueStage })));

/** WebGL available and motion allowed → three.js stage; otherwise the still SVG (R3 override). */
export function canUseStage(): boolean {
  if (typeof window === "undefined" || typeof matchMedia !== "function") return false;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return false;
  try {
    const c = document.createElement("canvas");
    return !!(c.getContext("webgl2") || c.getContext("webgl"));
  } catch {
    return false;
  }
}

type Props = { mesas: MesaEnMapa[]; seleccion?: number | null; onSelect?: (lugarId: number) => void; className?: string };

export function VenueMap(props: Props) {
  const [stage, setStage] = useState(canUseStage);
  useEffect(() => {
    if (typeof matchMedia !== "function") return;
    const mq = matchMedia("(prefers-reduced-motion: reduce)");
    const on = () => setStage(canUseStage());
    mq.addEventListener?.("change", on);
    return () => mq.removeEventListener?.("change", on);
  }, []);
  const still = <VenueMapStill {...props} />;
  if (!stage) return still;
  return (
    <Suspense fallback={still}>
      <VenueStage {...props} onFail={() => setStage(false)} />
    </Suspense>
  );
}
