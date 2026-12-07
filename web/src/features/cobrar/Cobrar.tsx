import { useEffect, useEffectEvent, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, ChargeCard, Chip, DemoBadge, PageHeader, PageLayout, Surface, VenueMap } from "../../lib/ui";
import { chargeParts, sampleMap, type BusinessMap } from "./businessMap";
import { watchFrames } from "./camera";
import { resolveDetection, type DetectionFrame } from "./detection";

export function Cobrar() {
  const [map, setMap] = useState<BusinessMap | null>(null);
  const [fallback, setFallback] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [frame, setFrame] = useState<DetectionFrame | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const detection = frame ? resolveDetection(frame, map?.mesas ?? []) : null;
  const table = fallback ? map?.mesas.find((mesa) => mesa.lugar_id === selected) : detection?.mesa;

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
          <p role="status" className="text-text-2">{fallback}</p>
          {map?.demo_data && <p className="text-text-2">El mapa del negocio no está disponible.</p>}
          {!map ? <p role="status">Cargando mesas…</p> : map.mesas.length ? (
            <VenueMap mesas={map.mesas} seleccion={selected} onSelect={setSelected} />
          ) : <p>No hay mesas registradas.</p>}
        </div>
      ) : (
        <div className="relative grid aspect-square [container-type:size] place-items-center overflow-hidden rounded-[var(--radius-lg)] border border-line bg-sunken md:aspect-[4/3]" style={{ maxHeight: "calc(100svh - 200px)" }}>
          <video ref={videoRef} aria-label="Visor de la cámara" autoPlay playsInline muted className="absolute inset-0 h-full w-full object-contain" />
          {frame && detection && (
            <>
              <div
                aria-hidden="true"
                className="pointer-events-none absolute"
                style={{
                  width: `min(100cqw, 100cqh * ${frame.width / frame.height})`,
                  height: `min(100cqh, 100cqw * ${frame.height / frame.width})`,
                }}
              >
                <div
                  className="absolute rounded-[var(--radius-md)] border-2 border-accent"
                  style={Object.fromEntries(Object.entries(detection.bounds).map(([side, value]) => [side, `${value}%`]))}
                />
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
        <fieldset disabled>
          <ChargeCard mesa={table.nombre} partes={chargeParts(table)} total_cents={table.total_cents} />
        </fieldset>
      ) : (
        <Surface>
          <p className="text-text-2">{table ? `${table.nombre} · Sin una cuenta para cobrar.` : "Selecciona una mesa para ver su cuenta."}</p>
        </Surface>
      )}
    />
  );
}
