// The APY-005 detector scripts register AR on the classic worker global.
let detector;
let scan;
let crop;

const MAX_SCAN_EDGE = 480;
// Printed marker edge in app/services/letreros.py. POSIT returns translations in meters.
const MARKER_EDGE_METERS = 0.2;

function readPixels(context, image, x, y, width, height, outputWidth = width, outputHeight = height) {
  if (context.canvas.width !== outputWidth) context.canvas.width = outputWidth;
  if (context.canvas.height !== outputHeight) context.canvas.height = outputHeight;
  context.drawImage(image, x, y, width, height, 0, 0, outputWidth, outputHeight);
  return context.getImageData(0, 0, outputWidth, outputHeight);
}

function refine(image, { id, corners }) {
  const xs = corners.map(({ x }) => x);
  const ys = corners.map(({ y }) => y);
  const left = Math.min(...xs);
  const top = Math.min(...ys);
  const right = Math.max(...xs);
  const bottom = Math.max(...ys);
  const margin = Math.max(12, Math.max(right - left, bottom - top) * 0.35);
  const x = Math.max(0, Math.floor(left - margin));
  const y = Math.max(0, Math.floor(top - margin));
  const width = Math.min(image.width, Math.ceil(right + margin)) - x;
  const height = Math.min(image.height, Math.ceil(bottom + margin)) - y;
  const hit = detector.detect(readPixels(crop, image, x, y, width, height)).find((marker) => marker.id === id);
  return hit ? hit.corners.map((point) => ({ x: point.x + x, y: point.y + y })) : corners;
}

self.onmessage = ({ data }) => {
  if (Array.isArray(data)) {
    importScripts(...data);
    detector = new AR.Detector({ dictionaryName: "ARUCO_4X4_1000", maxHammingDistance: 0 });
    const options = { willReadFrequently: true };
    scan = new OffscreenCanvas(1, 1).getContext("2d", options);
    crop = new OffscreenCanvas(1, 1).getContext("2d", options);
    return;
  }
  const { width, height } = data;
  try {
    const scale = Math.min(1, MAX_SCAN_EDGE / Math.max(width, height));
    const scanWidth = Math.max(1, Math.round(width * scale));
    const scanHeight = Math.max(1, Math.round(height * scale));
    const hits = detector.detect(readPixels(scan, data, 0, 0, width, height, scanWidth, scanHeight));
    // Without camera calibration, approximate the focal length with the frame's longest edge.
    const model = hits.length ? new POS.Posit(MARKER_EDGE_METERS, Math.max(width, height)) : null;
    const markers = hits.map(({ id, corners }) => {
      const scaled = corners.map(({ x, y }) => ({ x: x * width / scanWidth, y: y * height / scanHeight }));
      const refined = scale < 1 ? refine(data, { id, corners: scaled }) : scaled;
      const centered = refined.map(({ x, y }) => ({ x: x - width / 2, y: height / 2 - y }));
      const { bestError, bestRotation, bestTranslation } = model.pose(centered);
      const pose = bestError >= 0 && Number.isFinite(bestError) && bestTranslation.every(Number.isFinite)
        ? { rotation: bestRotation, translation: bestTranslation }
        : undefined;
      return { id, corners: refined, pose };
    });
    self.postMessage({ width, height, markers });
  } finally {
    data.close();
  }
};
