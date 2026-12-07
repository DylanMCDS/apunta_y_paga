// The APY-005 detector scripts register AR on the classic worker global.
let detector;

self.onmessage = ({ data }) => {
  if (Array.isArray(data)) {
    importScripts(...data);
    detector = new AR.Detector({ dictionaryName: "ARUCO_4X4_1000", maxHammingDistance: 0 });
    return;
  }
  const markers = detector.detect(data).map(({ id, corners }) => ({ id, corners }));
  self.postMessage({ width: data.width, height: data.height, markers });
};
