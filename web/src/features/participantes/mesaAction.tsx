import { useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, SectionHeader, Surface } from "../../lib/ui";
import type { MesaAction, MesaCtx } from "../../lib/ui/slots";
import { nombreDe, usePersonas } from "./estado";

/** Customer table page: the host decides on pending joiners live; a pending joiner sees the waiting state. */
function Participantes({ sesionId, participanteId }: MesaCtx) {
  const personas = usePersonas(sesionId);
  const [error, setError] = useState("");
  const [enCurso, setEnCurso] = useState<number | null>(null);

  const yo = personas.find((p) => p.id === participanteId);
  const pendientes = personas.filter((p) => p.estado === "pendiente" && p.id !== participanteId);

  async function decidir(id: number, accion: "aprobar" | "rechazar") {
    setError("");
    setEnCurso(id);
    try {
      await api(`/sesiones/${sesionId}/participantes/${id}/${accion}`, { method: "POST" });
    } catch {
      setError("No se pudo registrar tu decisión. Solo el anfitrión puede aceptar o rechazar.");
    } finally {
      setEnCurso(null);
    }
  }

  if (yo?.estado === "pendiente")
    return (
      <Surface>
        <p role="status" className="font-semibold">
          Esperando a que la mesa te acepte
        </p>
        <p className="mt-1 text-sm text-text-2">El anfitrión recibió tu solicitud.</p>
      </Surface>
    );
  if (yo?.estado === "rechazado" || yo?.estado === "removido")
    return (
      <Surface>
        <p role="status" className="font-semibold">
          {yo.estado === "rechazado" ? "La mesa no aceptó tu solicitud" : "Ya no formas parte de esta mesa"}
        </p>
      </Surface>
    );
  if (pendientes.length === 0) return null;

  return (
    <div className="flex flex-col gap-3" aria-label="Solicitudes para unirse">
      {pendientes.map((p) => (
        <Surface key={p.id}>
          <SectionHeader title={`${nombreDe(p)} quiere unirse a tu mesa`} aside={<Chip tone="warn">Pendiente</Chip>} />
          <div className="mt-3 flex gap-2">
            <Button variant="primary" disabled={enCurso === p.id} onClick={() => decidir(p.id, "aprobar")}>
              Aceptar
            </Button>
            <Button disabled={enCurso === p.id} onClick={() => decidir(p.id, "rechazar")}>
              Rechazar
            </Button>
          </div>
        </Surface>
      ))}
      {error && (
        <p role="alert" className="text-sm text-bad">
          {error}
        </p>
      )}
    </div>
  );
}

export const mesaAction: MesaAction = { id: "participantes", order: 10, Component: Participantes };
