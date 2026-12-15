import cvUrl from "js-aruco2/src/cv.js?url&no-inline";
import arucoUrl from "js-aruco2/src/aruco.js?url&no-inline";
import dictionaryUrl from "js-aruco2/src/dictionaries/aruco_4x4_1000.js?url&no-inline";
import svdUrl from "js-aruco2/src/svd.js?url&no-inline";
import positUrl from "js-aruco2/src/posit1.js?url&no-inline";

import { estimateStaffPosition, type DetectionFrame, type Marker, type MarkerPose } from "./detection";

type WorkerFrame = Omit<DetectionFrame, "markers"> & { markers: (Marker & { pose?: MarkerPose })[] };

export function watchFrames(
  video: HTMLVideoElement,
  onFrame: (frame: DetectionFrame) => void,
  onError: () => void,
) {
  const worker = new Worker(new URL("./detector.worker.js", import.meta.url));
  worker.postMessage([cvUrl, arucoUrl, dictionaryUrl, svdUrl, positUrl].map((url) => new URL(url, location.href).href));
  worker.onerror = onError;
  let stopped = false;
  let busy = false;
  let lastTime = -1;
  let frameRequest = requestAnimationFrame(readFrame);

  worker.onmessage = ({ data }: MessageEvent<WorkerFrame>) => {
    busy = false;
    onFrame({
      ...data,
      markers: data.markers.map(({ pose, ...marker }) => pose
        ? { ...marker, staffPosition: estimateStaffPosition(pose) }
        : marker),
    });
  };

  function readFrame() {
    frameRequest = requestAnimationFrame(readFrame);
    if (busy || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA || video.currentTime === lastTime) {
      return;
    }

    if (!video.videoWidth || !video.videoHeight) return;
    lastTime = video.currentTime;
    busy = true;
    void captureFrame();
  }

  async function captureFrame() {
    try {
      const image = await createImageBitmap(video);
      if (stopped) {
        image.close();
        return;
      }
      worker.postMessage(image, [image]);
    } catch {
      if (!stopped) onError();
    }
  }

  return () => {
    stopped = true;
    cancelAnimationFrame(frameRequest);
    worker.terminate();
  };
}
