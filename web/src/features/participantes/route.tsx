import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, PageHeader, PageLayout, SectionHeader, Surface } from "../../lib/ui";
import type { FeatureRoute } from "../../lib/ui/router";
import { nombreDe, usePersonas, type Persona } from "./estado";

const ESPERA_MS = 60_000;

function Participantes({ sesionId }: { sesionId: string }) {
  const { personas } = usePersonas(sesionId);
  const [ahora, setAhora] = useState(() => Date.now());
  const [confirmando, setConfirmando] = useState<number | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const t = setInterval(() => setAhora(Date.now()), 1000);
    return () => clearInterval(t);
  }, []);

  async function enviar(id: number, accion: "aprobar" | "remover") {
    setError("");
    try {
      await api(`/sesiones/${sesionId}/participantes/${id}/${accion}`, { method: "POST" });
      setConfirmando(null);
    } catch {
      setError("No se pudo completar la acción. Intenta de nuevo.");
    }
  }

  const vivos = personas.filter((p) => p.estado === "pendiente" || p.estado === "activo");
  const fila = (p: Persona) => {
    const resta = Math.max(0, Math.ceil((p.desde + ESPERA_MS - ahora) / 1000));
    return (
      <li key={p.id} className="flex flex-wrap items-center justify-between gap-3 border-t border-line py-3 first:border-t-0">
        <div className="flex items-center gap-2">
          <span className="font-semibold">{nombreDe(p)}</span>
          <Chip tone={p.estado === "pendiente" ? "warn" : "ok"} size="sm">
            {p.estado === "pendiente" ? "Pendiente" : "En la mesa"}
          </Chip>
        </div>
        {confirmando === p.id ? (
          <div className="flex flex-wrap items-center gap-2" role="group" aria-label={`Confirmar remover a ${nombreDe(p)}`}>
            <span className="text-sm">¿Remover a {nombreDe(p)} de la mesa?</span>
            <Button size="sm" onClick={() => enviar(p.id, "remover")}>
              Sí, remover
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setConfirmando(null)}>
              Cancelar
            </Button>
          </div>
        ) : (
          <div className="flex items-center gap-2">
            {p.estado === "pendiente" && (
              <Button size="sm" variant="primary" disabled={resta > 0} onClick={() => enviar(p.id, "aprobar")}>
                {resta > 0 ? `Aprobar en ${resta} s` : "Aprobar"}
              </Button>
            )}
            <Button size="sm" onClick={() => setConfirmando(p.id)}>
              Remover
            </Button>
          </div>
        )}
      </li>
    );
  };

  return (
    <PageLayout recipe="detail" header={<PageHeader title="Participantes de la mesa" />}>
      <Surface>
        <SectionHeader title="En esta mesa" />
        {vivos.length === 0 ? (
          <p className="text-sm text-text-2">Aún no hay movimientos. Las solicitudes aparecen aquí en vivo.</p>
        ) : (
          <ul>{vivos.map(fila)}</ul>
        )}
        {error && (
          <p role="alert" className="mt-2 text-sm text-bad">
            {error}
          </p>
        )}
      </Surface>
    </PageLayout>
  );
}

export const route: FeatureRoute = {
  path: "/participantes/:sesionId",
  Component: ({ params }) => <Participantes key={params.sesionId} sesionId={params.sesionId} />,
  shell: "owner",
};
