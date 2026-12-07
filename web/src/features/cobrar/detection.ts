type Marker = {
  id: number;
  corners: { x: number; y: number }[];
};

export type DetectionFrame = {
  width: number;
  height: number;
  markers: Marker[];
};

type MarkedTable = { marker_id: number | null };

export function resolveDetection<T extends MarkedTable>(
  frame: DetectionFrame,
  tables: readonly T[],
): { mesa: T; bounds: { left: number; top: number; width: number; height: number } } | null {
  for (const marker of frame.markers) {
    const mesa = tables.find((table) => table.marker_id === marker.id);
    if (!mesa) continue;

    const xs = marker.corners.map(({ x }) => x);
    const ys = marker.corners.map(({ y }) => y);
    const left = Math.min(...xs);
    const top = Math.min(...ys);

    return {
      mesa,
      bounds: {
        left: left * 100 / frame.width,
        top: top * 100 / frame.height,
        width: (Math.max(...xs) - left) * 100 / frame.width,
        height: (Math.max(...ys) - top) * 100 / frame.height,
      },
    };
  }
  return null;
}

/** The detected marker's corners as an SVG points string, in frame pixels (for the overlay that hugs the marker). */
export function markerPolygon(frame: DetectionFrame, markerId: number): string | null {
  const marker = frame.markers.find((candidate) => candidate.id === markerId);
  return marker ? marker.corners.map(({ x, y }) => `${x},${y}`).join(" ") : null;
}
