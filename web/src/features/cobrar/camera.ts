import cvUrl from "js-aruco2/src/cv.js?url&no-inline";
import arucoUrl from "js-aruco2/src/aruco.js?url&no-inline";
import dictionaryUrl from "js-aruco2/src/dictionaries/aruco_4x4_1000.js?url&no-inline";

import type { DetectionFrame } from "./detection";

export function watchFrames(
  video: HTMLVideoElement,
  onFrame: (frame: DetectionFrame) => void,
  onError: () => void,
) {
  const capture = document.createElement("canvas");
  const worker = new Worker(new URL("./detector.worker.js", import.meta.url));
  worker.postMessage([cvUrl, arucoUrl, dictionaryUrl].map((url) => new URL(url, location.href).href));
  worker.onerror = onError;
  let pixels: CanvasRenderingContext2D | null = null;
  let busy = false;
  let lastTime = -1;
  let frameRequest = requestAnimationFrame(readFrame);

  worker.onmessage = ({ data }: MessageEvent<DetectionFrame>) => {
    busy = false;
    onFrame(data);
  };

  function readFrame() {
    frameRequest = requestAnimationFrame(readFrame);
    if (busy || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || video.currentTime === lastTime) {
      return;
    }

    const scale = Math.min(1, 960 / Math.max(video.videoWidth, video.videoHeight));
    const width = Math.round(video.videoWidth * scale);
    const height = Math.round(video.videoHeight * scale);
    if (!width || !height) return;

    pixels ??= capture.getContext("2d", { willReadFrequently: true });
    if (!pixels) {
      onError();
      return;
    }

    lastTime = video.currentTime;
    if (capture.width !== width) capture.width = width;
    if (capture.height !== height) capture.height = height;
    pixels.drawImage(video, 0, 0, width, height);
    const image = pixels.getImageData(0, 0, width, height);
    busy = true;
    worker.postMessage(image, [image.data.buffer]);
  }

  return () => {
    cancelAnimationFrame(frameRequest);
    worker.terminate();
    capture.width = 0;
  };
}
