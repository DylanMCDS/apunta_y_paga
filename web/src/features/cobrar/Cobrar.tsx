import { useEffect, useEffectEvent, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, ChargeCard, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Surface, VenueMap, pesos } from "../../lib/ui";
import { chargeParts, chargeSummary, sampleMap, type BusinessMap } from "./businessMap";
import { watchFrames } from "./camera";
import { markerCenter, markerPolygon, resolveDetection, selectMarker, type DetectionFrame } from "./detection";

type ChargeStatus = "pending" | "sent" | "partial" | "error" | "busy";

// 409: the server lock says someone else is charging this table (api() drops the holder's name).
const BUSY = "Otra persona del equipo está cobrando esta mesa. Intenta en un momento.";

const chargeMessage: Record<ChargeStatus, string> = {
  pending: "Enviando cobros…",
  sent: "Cobros enviados.",
  partial: "Algunos cobros no se pudieron enviar. Puedes volver a intentarlo.",
  error: "No se pudo confirmar el envío de los cobros. Puedes volver a intentarlo.",
  busy: BUSY,
};

function oneMessage(nombre: string, status: ChargeStatus): string {
  if (status === "pending") return `Enviando cobro a ${nombre}…`;
  if (status === "sent") return `Cobro enviado a ${nombre}.`;
  if (status === "busy") return BUSY;
  return `No se pudo enviar el cobro a ${nombre}. Puedes volver a intentarlo.`;
}

type Modo = "partes_iguales" | "por_consumo" | "uno_paga" | "monto_libre";

const MODOS: { modo: Modo; label: string }[] = [
  { modo: "partes_iguales", label: "Partes iguales" },
  { modo: "por_consumo", label: "Por consumo" },
  { modo: "uno_paga", label: "Yo pago todo" },
  { modo: "monto_libre", label: "Monto libre" },
];

type Opciones = { sesion: number; vista: "division" | "uno" };
type Previa = { sesion: number; modo: Modo; partes?: Record<string, number>; error?: boolean };

export function Cobrar() {
  const [map, setMap] = useState<BusinessMap | null>(null);
  const [fallback, setFallback] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [frame, setFrame] = useState<DetectionFrame | null>(null);
  const [preferredMarker, setPreferredMarker] = useState<number | null>(null);
  const [charges, setCharges] = useState<Partial<Record<number, ChargeStatus>>>({});
  const [singles, setSingles] = useState<Partial<Record<number, { nombre: string; status: ChargeStatus }>>>({});
  const [opciones, setOpciones] = useState<Opciones | null>(null);
  const [previa, setPrevia] = useState<Previa | null>(null);
  const sending = useRef(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const marker = frame ? selectMarker(frame, preferredMarker) : undefined;
  const detection = frame && marker ? resolveDetection(frame, map?.mesas ?? [], marker) : null;
  const foreignMarker = !fallback && map && marker && !detection;
  const table = fallback ? map?.mesas.find((mesa) => mesa.lugar_id === selected) : detection?.mesa;
  const sessionId = table?.sesion_id;
  const chargeStatus = sessionId == null ? undefined : charges[sessionId];
  const single = sessionId == null ? undefined : singles[sessionId];
  const vista = opciones && opciones.sesion === sessionId ? opciones.vista : null;
  const previaMesa = previa && previa.sesion === sessionId ? previa : null;
  const canCharge = !map?.demo_data && sessionId != null &&
    (table?.estado === "cuenta" || table?.estado === "cobrando") && chargeStatus !== "sent";
  const status = single ? oneMessage(single.nombre, single.status) : chargeStatus && chargeMessage[chargeStatus];

  /** All active people, or one (`participante_ids=[id]`). Charging one never locks the rest of the table. */
  async function charge(one?: { id: number; nombre: string }) {
    if (!canCharge || sending.current) return;
    sending.current = true;
    const mark = (next: ChargeStatus) => one
      ? setSingles((current) => ({ ...current, [sessionId]: { nombre: one.nombre, status: next } }))
      : setCharges((current) => ({ ...current, [sessionId]: next }));
    if (!one) setSingles((current) => ({ ...current, [sessionId]: undefined }));
    mark("pending");
    try {
      const init = one
        ? { method: "POST", body: JSON.stringify({ participante_ids: [one.id] }) }
        : { method: "POST" };
      let result: { fallidos: number[] };
      try {
        result = await api<{ fallidos: number[] }>(`/sesiones/${sessionId}/cobrar`, init);
      } catch (error) {
        // 403: the amount is over the business PIN threshold; confirm the PIN once and retry.
        if (!(error instanceof Error && error.message.startsWith("403"))) throw error;
        const pin = window.prompt("Monto grande: escribe tu PIN para cobrar");
        if (!pin) throw error;
        await api(`/auth/personal/confirmar`, { method: "POST", body: JSON.stringify({ pin }) });
        result = await api<{ fallidos: number[] }>(`/sesiones/${sessionId}/cobrar`, init);
      }
      mark(result.fallidos.length ? "partial" : "sent");
    } catch (error) {
      mark(error instanceof Error && error.message.startsWith("409") ? "busy" : "error");
    } finally {
      sending.current = false;
    }
  }

  /** "Cambiar división": the split modes of the bill (APY-013/APY-039), previewed with the server's amounts. */
  async function preview(modo: Modo) {
    if (sessionId == null) return;
    setPrevia({ sesion: sessionId, modo });
    try {
      const cuenta = await api<{ partes: Record<string, number> }>(`/sesiones/${sessionId}/cuenta?modo=${modo}`);
      setPrevia((current) => current?.sesion === sessionId && current.modo === modo ? { ...current, partes: cuenta.partes } : current);
    } catch {
      setPrevia((current) => current?.sesion === sessionId && current.modo === modo ? { ...current, error: true } : current);
    }
  }

  function toggle(next: Opciones["vista"]) {
    if (sessionId == null) return;
    setOpciones(vista === next ? null : { sesion: sessionId, vista: next });
  }

  const onFrame = useEffectEvent((result: DetectionFrame) => {
    setFrame(result.markers.length ? result : null);
    setPreferredMarker((current) => result.markers.some(({ id }) => id === current) ? current : null);
    return result.markers.some(({ id }) => map?.mesas.some((mesa) => mesa.marker_id === id));
  });

  useEffect(() => {
    const controller = new AbortController();
    api<BusinessMap>("/negocio/mapa", { signal: controller.signal })
      .then((response) => {
        if (!controller.signal.aborted) setMap(response);
      })
      .catch(() => {
        if (!controller.signal.aborted) setMap(sampleMap);
      });
    return () => controller.abort();
  }, []);

  useEffect(() => {
    const video = videoRef.current;
    if (!video || fallback) return;

    let closed = false;
    let stream: MediaStream | undefined;
    let stopFrames: (() => void) | undefined;
    let timeout: number | undefined;
    const showMap = () => {
      if (!closed) setFallback("No se detectó un letrero. Toca una mesa del mapa.");
    };
    async function openCamera(preview: HTMLVideoElement) {
      try {
        stream = await navigator.mediaDevices.getUserMedia({
          audio: false,
          video: { facingMode: { ideal: "environment" } },
        });
        if (closed) {
          stream.getTracks().forEach((track) => track.stop());
          return;
        }
        preview.srcObject = stream;
        timeout = window.setTimeout(showMap, 5_000);
        stopFrames = watchFrames(preview, (result) => {
          if (closed) return;
          if (onFrame(result)) {
            window.clearTimeout(timeout);
            timeout = undefined;
          } else {
            timeout ??= window.setTimeout(showMap, 5_000);
          }
        }, showMap);
      } catch {
        if (!closed) setFallback("No se pudo abrir la cámara. Toca una mesa del mapa.");
      }
    }
    void openCamera(video);

    return () => {
      closed = true;
      window.clearTimeout(timeout);
      stopFrames?.();
      stream?.getTracks().forEach((track) => track.stop());
      video.srcObject = null;
    };
  }, [fallback]);

  return (
    <PageLayout
      recipe="map"
      header={<PageHeader title="Cobrar" subtitle="Apunta la cámara al letrero de la mesa" actions={map?.demo_data && <DemoBadge />} />}
      stage={fallback ? (
        <div className="space-y-3">
          <Surface size="sm">
            <SectionHeader title="Modo manual" size="sm" aside={<Chip size="sm">{fallback.includes("letrero") ? "Sin letrero" : "Sin cámara"}</Chip>} />
            <p role="status" className="mt-2 text-sm text-text-2">{fallback}</p>
            {map?.demo_data && <p className="mt-2 text-sm text-text-2">Mapa de muestra: no pudimos cargar el del negocio.</p>}
          </Surface>
          {!map ? <p role="status">Cargando mesas…</p> : map.mesas.length ? (
            <VenueMap mesas={map.mesas} seleccion={selected} onSelect={setSelected} />
          ) : <p>No hay mesas registradas.</p>}
        </div>
      ) : (
        <div className="relative grid aspect-[4/3] [container-type:size] place-items-center overflow-hidden rounded-[var(--radius-lg)] border border-line bg-sunken" style={{ maxHeight: "calc(100svh - 200px)" }}>
          <video ref={videoRef} aria-label="Visor de la cámara" autoPlay playsInline muted className="absolute inset-0 h-full w-full object-cover" />
          <span aria-hidden="true" className="pointer-events-none absolute h-5 w-5 rounded-full border-2 border-white/80 shadow-sm" />
          {frame && marker && (
            <>
              <div
                className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2"
                style={{
                  width: `max(100cqw, 100cqh * ${frame.width / frame.height})`,
                  height: `max(100cqh, 100cqw * ${frame.height / frame.width})`,
                }}
              >
                <svg aria-hidden="true" viewBox={`0 0 ${frame.width} ${frame.height}`} preserveAspectRatio="none" className="h-full w-full overflow-visible">
                  {frame.markers.map(({ id }) => (
                    <polygon
                      key={id}
                      points={markerPolygon(frame, id) ?? ""}
                      className={id === marker.id ? "fill-accent/15 stroke-accent" : "fill-black/45 stroke-white/60"}
                      strokeWidth={id === marker.id ? 3 : 2}
                      strokeLinejoin="round"
                      vectorEffect="non-scaling-stroke"
                    />
                  ))}
                </svg>
                {frame.markers.filter(({ id }) => id !== marker.id).map((candidate) => {
                  const { x, y } = markerCenter(candidate);
                  const name = map?.mesas.find((mesa) => mesa.marker_id === candidate.id)?.nombre;
                  return (
                    <button
                      key={candidate.id}
                      type="button"
                      aria-label={name ?? `Letrero ${candidate.id}`}
                      className="pointer-events-auto absolute h-11 w-11 -translate-x-1/2 -translate-y-1/2 cursor-pointer rounded-md focus-visible:outline-2 focus-visible:outline-white"
                      style={{ left: `${x * 100 / frame.width}%`, top: `${y * 100 / frame.height}%` }}
                      onClick={() => setPreferredMarker(candidate.id)}
                    />
                  );
                })}
              </div>
              {detection && (
                <div className="pointer-events-none absolute top-4">
                  <Chip tone="accent">{detection.mesa.nombre} · detectada</Chip>
                </div>
              )}
            </>
          )}
          <Button className="absolute right-4 bottom-4" onClick={() => setFallback("Toca una mesa del mapa.")}>
            Elegir en el mapa
          </Button>
        </div>
      )}
      panel={foreignMarker ? (
        <Surface>
          <p role="alert" className="font-semibold">Letrero no reconocido: revísalo</p>
        </Surface>
      ) : table?.participantes.length ? (
        <div className="space-y-3">
          <fieldset
            className="space-y-3"
            disabled={!canCharge || Object.values(charges).includes("pending") || Object.values(singles).some((one) => one?.status === "pending")}
          >
            <ChargeCard mesa={table.nombre} partes={chargeParts(table)} total_cents={chargeSummary(table).total_cents} nota={chargeSummary(table).nota} onCobrar={() => charge()} />
            <div className="grid grid-cols-2 gap-2">
              <Button size="sm" aria-expanded={vista === "division"} onClick={() => toggle("division")}>Cambiar división</Button>
              <Button size="sm" aria-expanded={vista === "uno"} onClick={() => toggle("uno")}>Cobrar a uno</Button>
            </div>
            {vista === "division" && (
              <Surface size="sm">
                <SectionHeader title="Cambiar división" size="sm" />
                <div className="mt-3 flex flex-wrap gap-2">
                  {MODOS.map(({ modo, label }) => (
                    <Button key={modo} size="sm" className={previaMesa?.modo === modo ? "!border-2 !border-text" : undefined} aria-pressed={previaMesa?.modo === modo} onClick={() => preview(modo)}>
                      {label}
                    </Button>
                  ))}
                </div>
                {previaMesa?.partes && (
                  <ul className="mt-3 divide-y divide-line border-y border-line text-sm">
                    {table.participantes.map((person) => (
                      <li key={person.nombre} className="flex justify-between py-2">
                        <span>{person.nombre}</span>
                        <span className="tnum">{pesos(previaMesa.partes?.[String(person.participante_id)] ?? 0)}</span>
                      </li>
                    ))}
                  </ul>
                )}
                {previaMesa?.error && <p className="mt-3 text-sm text-text-2">No se pudo calcular esta división.</p>}
                <p className="mt-3 text-xs text-text-2">Vista previa. El cobro usa la división que eligió la mesa.</p>
              </Surface>
            )}
            {vista === "uno" && (
              <Surface size="sm">
                <SectionHeader title="Cobrar a uno" size="sm" />
                <div className="mt-3 grid gap-2">
                  {chargeParts(table).map((parte, index) => {
                    const id = table.participantes[index].participante_id;
                    return parte.estado === "pagado" || id == null ? null : (
                      <Button key={parte.nombre} size="sm" className="justify-between" onClick={() => charge({ id, nombre: parte.nombre })}>
                        <span>{`Cobrar a ${parte.nombre}`}</span>
                        <span className="tnum">{pesos(parte.monto_cents)}</span>
                      </Button>
                    );
                  })}
                </div>
              </Surface>
            )}
          </fieldset>
          {status && <p role="status" className="text-text-2">{status}</p>}
        </div>
      ) : (
        <Surface>
          <p className="text-text-2">{table ? `${table.nombre} · Sin una cuenta para cobrar.` : "Selecciona una mesa para ver su cuenta."}</p>
        </Surface>
      )}
    />
  );
}
