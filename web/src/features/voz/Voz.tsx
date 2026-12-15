import { useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, SectionHeader, Surface } from "../../lib/ui/kit";
import { pesos } from "../../lib/ui/money";

type Opcion = { producto_id: number; nombre: string };
type Item = { producto_id: number; nombre: string; cantidad: number; modificadores: string[]; subtotal_cents: number };
type Candidato = { texto: string; opciones: Opcion[] };
export type Borrador = {
  intencion: string;
  transcripcion: string;
  items: Item[];
  candidatos: Candidato[];
  total_cents: number;
};

type Fase = "listo" | "grabando" | "procesando" | "borrador" | "guardando" | "hecho";

function aBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const lector = new FileReader();
    lector.onload = () => resolve(String(lector.result).split(",")[1] ?? "");
    lector.onerror = () => reject(lector.error);
    lector.readAsDataURL(blob);
  });
}

export function Voz({ sesionId, mesaNombre }: { sesionId: number; mesaNombre: string }) {
  const [fase, setFase] = useState<Fase>("listo");
  const [borrador, setBorrador] = useState<Borrador | null>(null);
  const [elegidos, setElegidos] = useState<Record<number, number>>({});
  const [error, setError] = useState("");
  const grabadora = useRef<MediaRecorder | null>(null);
  const flujo = useRef<MediaStream | null>(null);
  const enVuelo = useRef(false);
  const sosteniendo = useRef(false);

  async function empezar() {
    if (fase === "grabando" || fase === "procesando" || fase === "guardando") return;
    setError("");
    sosteniendo.current = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      flujo.current = stream;
      if (!sosteniendo.current) {
        stream.getTracks().forEach((t) => t.stop());
        return;
      }
      const trozos: Blob[] = [];
      const rec = new MediaRecorder(stream);
      rec.ondataavailable = (e) => trozos.push(e.data);
      rec.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        void enviar(new Blob(trozos, { type: rec.mimeType || "audio/webm" }));
      };
      grabadora.current = rec;
      rec.start();
      setFase("grabando");
    } catch {
      sosteniendo.current = false;
      setError("No pudimos usar el micrófono. Revisa el permiso.");
    }
  }

  function soltar() {
    sosteniendo.current = false;
    const rec = grabadora.current;
    if (!rec) return;
    grabadora.current = null;
    setFase("procesando");
    rec.stop();
  }

  async function enviar(blob: Blob) {
    if (enVuelo.current) return;
    enVuelo.current = true;
    try {
      const audio_b64 = await aBase64(blob);
      const out = await api<Borrador>("/comandas/voz", { method: "POST", body: JSON.stringify({ audio_b64 }) });
      setBorrador(out);
      setElegidos({});
      setFase("borrador");
    } catch {
      setError("No entendimos el audio. Intenta de nuevo.");
      setFase("listo");
    } finally {
      enVuelo.current = false;
    }
  }

  const pendientes = borrador ? borrador.candidatos.filter((_, i) => elegidos[i] === undefined) : [];

  async function confirmar() {
    if (!borrador || enVuelo.current || pendientes.length > 0) return;
    enVuelo.current = true;
    setFase("guardando");
    const lineas = borrador.items.map((i) => ({ producto_id: i.producto_id, cantidad: i.cantidad }));
    borrador.candidatos.forEach((_, i) => lineas.push({ producto_id: elegidos[i], cantidad: 1 }));
    try {
      await api(`/sesiones/${sesionId}/cargos`, { method: "POST", body: JSON.stringify({ lineas }) });
      setFase("hecho");
    } catch {
      setError("No se pudo guardar. Intenta de nuevo.");
      setFase("borrador");
      enVuelo.current = false;
    }
  }

  function corregir() {
    setBorrador(null);
    setElegidos({});
    setFase("listo");
  }

  if (fase === "hecho") {
    return (
      <Surface>
        <p className="font-medium">Cargos creados en {mesaNombre}</p>
        <Button className="mt-3" onClick={() => { enVuelo.current = false; corregir(); }}>
          Dictar otro
        </Button>
      </Surface>
    );
  }

  const mostrandoBorrador = borrador !== null && (fase === "borrador" || fase === "guardando");

  return (
    <div className="space-y-4">
      {mostrandoBorrador && borrador && (
        <Surface>
          <SectionHeader title={`${mesaNombre} · borrador`} />
          <p className="mt-1 text-sm text-text-2">“{borrador.transcripcion}”</p>
          <ul className="mt-3 divide-y divide-line">
            {borrador.items.map((i) => (
              <li key={i.producto_id} className="flex items-baseline justify-between gap-3 py-2">
                <span>
                  {i.cantidad}× {i.nombre}
                  {i.modificadores.length > 0 && <span className="text-text-2"> · {i.modificadores.join(", ")}</span>}
                </span>
                <span className="font-mono tabular-nums">{pesos(i.subtotal_cents)}</span>
              </li>
            ))}
          </ul>
          {borrador.candidatos.map((c, idx) => (
            <div key={`${c.texto}-${idx}`} className="mt-3 border-t border-line pt-3">
              <p className="text-sm">
                <Chip tone="warn">¿Cuál es “{c.texto}”?</Chip>
              </p>
              <div className="mt-2 flex flex-wrap gap-2">
                {c.opciones.map((o) => (
                  <Button
                    key={o.producto_id}
                    size="sm"
                    variant={elegidos[idx] === o.producto_id ? "primary" : "secondary"}
                    aria-pressed={elegidos[idx] === o.producto_id}
                    onClick={() => setElegidos((e) => ({ ...e, [idx]: o.producto_id }))}
                  >
                    {o.nombre}
                  </Button>
                ))}
              </div>
            </div>
          ))}
          <p className="mt-4 flex items-baseline justify-between border-t border-line pt-3 text-xl font-semibold">
            <span>Total {mesaNombre}</span>
            <span className="font-mono tabular-nums">{pesos(borrador.total_cents)}</span>
          </p>
          {pendientes.length > 0 && <p className="mt-2 text-sm text-text-2">Elige una opción para confirmar.</p>}
          {error && <p role="alert" className="mt-2 text-sm">{error}</p>}
          <div className="mt-4 grid grid-cols-2 gap-2">
            <Button variant="primary" disabled={pendientes.length > 0 || fase === "guardando"} onClick={confirmar}>
              Confirmar
            </Button>
            <Button disabled={fase === "guardando"} onClick={corregir}>
              Corregir
            </Button>
          </div>
        </Surface>
      )}

      {!mostrandoBorrador && (
        <Surface>
          <p className="text-sm text-text-2">Dicta el pedido de {mesaNombre}. El audio no se guarda.</p>
          <Button
            variant="primary"
            className="mt-3 w-full min-h-16 select-none touch-none text-lg"
            disabled={fase === "procesando"}
            onPointerDown={() => void empezar()}
            onPointerUp={soltar}
            onPointerLeave={soltar}
            onKeyDown={(e) => { if ((e.key === " " || e.key === "Enter") && !e.repeat) void empezar(); }}
            onKeyUp={(e) => { if (e.key === " " || e.key === "Enter") soltar(); }}
          >
            <span aria-hidden="true" className="mr-2">●</span>
            {fase === "grabando" ? "Escuchando… suelta para enviar" : fase === "procesando" ? "Procesando…" : "Mantén para hablar"}
          </Button>
          {error && <p role="alert" className="mt-2 text-sm">{error}</p>}
        </Surface>
      )}
    </div>
  );
}
