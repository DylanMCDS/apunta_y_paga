import { useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { Button, ChargeCard, DemoBadge, PageHeader, PageLayout, Surface, VenueMap } from "../../lib/ui";
import { chargeParts, sampleMap, type BusinessMap } from "./businessMap";

export function Cobrar() {
  const [map, setMap] = useState<BusinessMap | null>(null);
  const [fallback, setFallback] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const videoRef = useRef<HTMLVideoElement>(null);
  const table = map?.mesas.find((mesa) => mesa.lugar_id === selected);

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
      } catch {
        if (!closed) setFallback("No se pudo abrir la cámara. Toca una mesa del mapa.");
      }
    }
    void openCamera(video);

    return () => {
      closed = true;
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
        <div className="relative grid aspect-square place-items-center overflow-hidden rounded-[var(--radius-lg)] border border-line bg-sunken md:aspect-[4/3]" style={{ maxHeight: "calc(100svh - 200px)" }}>
          <video ref={videoRef} aria-label="Visor de la cámara" autoPlay playsInline muted className="absolute inset-0 h-full w-full object-contain" />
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
