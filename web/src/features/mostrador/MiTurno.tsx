import { Chip, Surface } from "../../lib/ui";
import { useFila } from "./fila";

/** Customer page in counter mode: "Eres el #N", live. */
export function MiTurno({ sesionId, negocioId }: { sesionId: number; negocioId: number | null }) {
  const fila = useFila(negocioId);
  const mio = fila?.find((t) => t.sesion_id === sesionId);
  return (
    <section aria-label="Tu turno">
      <Surface>
        {fila === null ? (
          <p className="text-text-2">Cargando tu turno…</p>
        ) : mio ? (
          <>
            <p className="tnum text-4xl font-semibold">Eres el #{mio.posicion}</p>
            <p className="mt-2 text-text-2">{mio.listo ? "Es tu turno: acércate al mostrador." : "Te avisamos cuando sea tu turno."}</p>
            {mio.listo && <Chip tone="accent">Listo para cobrar</Chip>}
          </>
        ) : (
          <p className="text-text-2">Ya no estás en la fila.</p>
        )}
      </Surface>
    </section>
  );
}
