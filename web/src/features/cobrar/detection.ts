export type Marker = {
  id: number;
  corners: { x: number; y: number }[];
  staffPosition?: StaffPosition;
};

export type DetectionFrame = {
  width: number;
  height: number;
  markers: Marker[];
};

type MarkedTable = { marker_id: number | null };

export type MarkerPose = { rotation: number[][]; translation: number[] };

export type StaffPosition = { x: number; y: number; z: number };

/** Camera position in the marker coordinate frame, in the pose model's length units. */
export function estimateStaffPosition({ rotation, translation }: MarkerPose): StaffPosition {
  const position = (axis: number) => -translation.reduce(
    (sum, value, index) => sum + rotation[index][axis] * value, 0,
  );
  return { x: position(0), y: position(1), z: position(2) };
}

export function markerCenter({ corners }: Marker) {
  return {
    x: corners.reduce((sum, point) => sum + point.x, 0) / corners.length,
    y: corners.reduce((sum, point) => sum + point.y, 0) / corners.length,
  };
}

export function selectMarker(frame: DetectionFrame, preferredId?: number | null): Marker | undefined {
  let nearest: Marker | undefined;
  let nearestDistance = Infinity;
  for (const marker of frame.markers) {
    if (marker.id === preferredId) return marker;
    const { x, y } = markerCenter(marker);
    const distance = (x - frame.width / 2) ** 2 + (y - frame.height / 2) ** 2;
    if (distance < nearestDistance) {
      nearest = marker;
      nearestDistance = distance;
    }
  }
  return nearest;
}

export function resolveDetection<T extends MarkedTable>(
  frame: DetectionFrame,
  tables: readonly T[],
  marker = selectMarker(frame),
): { mesa: T; bounds: { left: number; top: number; width: number; height: number } } | null {
  if (!marker) return null;
  const mesa = tables.find((table) => table.marker_id === marker.id);
  if (!mesa) return null;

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

/** The detected marker's corners as an SVG points string, in frame pixels (for the overlay that hugs the marker). */
export function markerPolygon(frame: DetectionFrame, markerId: number): string | null {
  const marker = frame.markers.find((candidate) => candidate.id === markerId);
  return marker ? marker.corners.map(({ x, y }) => `${x},${y}`).join(" ") : null;
}
