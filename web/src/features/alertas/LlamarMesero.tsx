import { useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, Surface } from "../../lib/ui";
import type { MesaCtx } from "../../lib/ui/slots";

/** The customer cannot see when staff attended: after this long the button comes back (the server collapses a repeat while one is still pending). */
export const REINTENTO_MS = 45_000;

/** "Llamar mesero" (APY-077): POST /sesiones/{id}/llamar; after a call it can be made again once the wait has passed. */
export function LlamarMesero({ sesionId, participanteId }: MesaCtx) {
  const [estado, setEstado] = useState<"idle" | "pending" | "sent" | "error">("idle");
  const enVuelo = useRef(false);
  const timer = useRef<ReturnType<typeof setTimeout>>(undefined);
  useEffect(() => () => clearTimeout(timer.current), []);
  if (sesionId == null || participanteId == null) return null;

  const llamar = () => {
    if (enVuelo.current) return;
    enVuelo.current = true;
    setEstado("pending");
    api(`/sesiones/${sesionId}/llamar`, { method: "POST", body: JSON.stringify({}) })
      .then(() => {
        setEstado("sent");
        timer.current = setTimeout(() => {
          enVuelo.current = false;
          setEstado("idle");
        }, REINTENTO_MS);
      })
      .catch(() => {
        enVuelo.current = false;
        setEstado("error");
      });
  };

  return (
    <Surface size="sm">
      {estado === "sent" ? (
        <p className="font-semibold">Avisamos al mesero: ya viene a tu mesa.</p>
      ) : (
        <Button className="w-full" disabled={estado === "pending"} onClick={llamar}>
          Llamar mesero
        </Button>
      )}
      {estado === "error" && (
        <p role="alert" className="mt-2 text-sm">
          No pudimos avisar al mesero. Intenta de nuevo.
        </p>
      )}
    </Surface>
  );
}
