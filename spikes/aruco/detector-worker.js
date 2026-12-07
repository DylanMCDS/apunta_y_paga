importScripts(
  "./vendor/cv.js",
  "./vendor/aruco.js",
  "./vendor/dictionaries/aruco_4x4_1000.js",
);

const detector = new AR.Detector({
  dictionaryName: "ARUCO_4X4_1000",
  maxHammingDistance: 0,
});

self.onmessage = ({ data: image }) => {
  const markers = detector.detect(image).map(({ id, corners }) => ({ id, corners }));
  self.postMessage({ width: image.width, height: image.height, markers });
};
