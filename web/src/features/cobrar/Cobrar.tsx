import { useEffect, useEffectEvent, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, ChargeCard, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Surface, VenueMap } from "../../lib/ui";
import { chargeParts, chargeSummary, sampleMap, type BusinessMap } from "./businessMap";
import { watchFrames } from "./camera";
import { markerPolygon, resolveDetection, type DetectionFrame } from "./detection";

type ChargeStatus = "pending" | "sent" | "partial" | "error";

const chargeMessage: Record<ChargeStatus, string> = {
  pending: "Enviando cobros…",
  sent: "Cobros enviados.",
  partial: "Algunos cobros no se pudieron enviar. Puedes volver a intentarlo.",
  error: "No se pudo confirmar el envío de los cobros. Puedes volver a intentarlo.",
};

export function Cobrar() {
  const [map, setMap] = useState<BusinessMap | null>(null);
  const [fallback, setFallback] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [frame, setFrame] = useState<DetectionFrame | null>(null);
  const [charges, setCharges] = useState<Partial<Record<number, ChargeStatus>>>({});
  const [panel, setPanel] = useState<"division" | "uno" | null>(null);
  const sending = useRef(false);
  const videoRef = useRef<HTMLVideoElement>(null);
  const detection = frame ? resolveDetection(frame, map?.mesas ?? []) : null;
  const table = fallback ? map?.mesas.find((mesa) => mesa.lugar_id === selected) : detection?.mesa;
  const sessionId = table?.sesion_id;
  const chargeStatus = sessionId == null ? undefined : charges[sessionId];
  const canCharge = !map?.demo_data && sessionId != null &&
    (table?.estado === "cuenta" || table?.estado === "cobrando") && chargeStatus !== "sent";

  async function chargeTable() {
    if (!canCharge || sending.current) return;
    sending.current = true;
    setCharges((current) => ({ ...current, [sessionId]: "pending" }));
    try {
      const result = await api<{ fallidos: number[] }>(`/sesiones/${sessionId}/cobrar`, { method: "POST" });
      setCharges((current) => ({ ...current, [sessionId]: result.fallidos.length ? "partial" : "sent" }));
    } catch {
      setCharges((current) => ({ ...current, [sessionId]: "error" }));
    } finally {
      sending.current = false;
    }
  }

  const onFrame = useEffectEvent((result: DetectionFrame) => {
    setFrame(result.markers.length ? result : null);
    return Boolean(resolveDetection(result, map?.mesas ?? []));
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
          {frame && detection && (
            <>
              <div
                aria-hidden="true"
                className="pointer-events-none absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2"
                style={{
                  width: `max(100cqw, 100cqh * ${frame.width / frame.height})`,
                  height: `max(100cqh, 100cqw * ${frame.height / frame.width})`,
                }}
              >
                <svg viewBox={`0 0 ${frame.width} ${frame.height}`} preserveAspectRatio="none" className="h-full w-full overflow-visible">
                  <polygon
                    points={markerPolygon(frame, detection.mesa.marker_id ?? -1) ?? ""}
                    className="fill-accent/15 stroke-accent"
                    strokeWidth={3}
                    strokeLinejoin="round"
                    vectorEffect="non-scaling-stroke"
                  />
                </svg>
              </div>
              <div className="absolute top-4">
                <Chip tone="accent">{detection.mesa.nombre} · detectada</Chip>
              </div>
            </>
          )}
          <Button className="absolute right-4 bottom-4" onClick={() => setFallback("Toca una mesa del mapa.")}>
            Elegir en el mapa
          </Button>
        </div>
      )}
      panel={table?.participantes.length ? (
        <div className="space-y-3">
          <fieldset disabled={!canCharge || Object.values(charges).includes("pending")}>
            <ChargeCard mesa={table.nombre} partes={chargeParts(table)} total_cents={chargeSummary(table).total_cents} nota={chargeSummary(table).nota} onCobrar={chargeTable} />
            <div className="mt-3 grid grid-cols-2 gap-2">
              <Button onClick={() => setPanel("division")}>Cambiar división</Button>
              <Button onClick={() => setPanel("uno")}>Cobrar a uno</Button>
            </div>
            {panel === "division" && ["Partes iguales", "Por consumo", "Yo pago todo", "Monto libre"].map((label) => (
              <Button key={label}>{label}</Button>
            ))}
            {panel === "uno" && table.participantes.map((person) => (
              <Button key={person.nombre} onClick={chargeTable}>{`Cobrar a ${person.nombre}`}</Button>
            ))}
          </fieldset>
          {chargeStatus && <p role="status" className="text-text-2">{chargeMessage[chargeStatus]}</p>}
        </div>
      ) : (
        <Surface>
          <p className="text-text-2">{table ? `${table.nombre} · Sin una cuenta para cobrar.` : "Selecciona una mesa para ver su cuenta."}</p>
        </Surface>
      )}
    />
  );
}
