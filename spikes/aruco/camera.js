const cameraButton = document.querySelector("#camera");
const measureButton = document.querySelector("#measure");
const status = document.querySelector("#status");
const detected = document.querySelector("#detected");
const measurement = document.querySelector("#measurement");
const preview = document.querySelector("#preview");
const video = document.querySelector("video");
const overlay = document.querySelector("canvas");
const pen = overlay.getContext("2d");
const capture = document.createElement("canvas");
const pixels = capture.getContext("2d", { willReadFrequently: true });
const longestEdge = 960;
const referenceId = 4;
const measurementMs = 10_000;
const format = new Intl.NumberFormat("es-MX", { maximumFractionDigits: 1 });

let session;

function stop(message = "Cámara apagada.") {
  if (!session) return;
  const current = session;
  session = null;
  if (typeof video.cancelVideoFrameCallback === "function") {
    video.cancelVideoFrameCallback(current.frameRequest);
  } else {
    cancelAnimationFrame(current.frameRequest);
  }
  clearTimeout(current.sample?.timer);
  if (current.sample) measurement.textContent = "Medición cancelada.";
  current.worker?.terminate();
  current.stream?.getTracks().forEach((track) => track.stop());
  video.srcObject = null;
  capture.width = 0;
  overlay.width = 0;
  preview.hidden = true;
  cameraButton.textContent = "Iniciar cámara";
  measureButton.disabled = true;
  detected.textContent = "Marcadores detectados: —";
  status.textContent = message;
}

function draw({ width, height, markers }) {
  if (overlay.width !== width || overlay.height !== height) {
    overlay.width = width;
    overlay.height = height;
  }
  pen.clearRect(0, 0, width, height);
  const fontSize = Math.max(16, Math.round(width / 25));
  pen.font = `bold ${fontSize}px system-ui`;
  pen.textBaseline = "top";
  pen.lineWidth = Math.max(3, width / 150);
  pen.strokeStyle = "#63ffa0";

  for (const { id, corners } of markers) {
    pen.beginPath();
    pen.moveTo(corners[0].x, corners[0].y);
    for (const { x, y } of corners.slice(1)) pen.lineTo(x, y);
    pen.closePath();
    pen.stroke();

    const label = `ID ${id}`;
    const labelWidth = pen.measureText(label).width + 12;
    const x = Math.max(0, Math.min(width - labelWidth, ...corners.map((point) => point.x)));
    const y = Math.max(0, Math.min(...corners.map((point) => point.y)) - fontSize - 8);
    pen.fillStyle = "#142019";
    pen.fillRect(x, y, labelWidth, fontSize + 8);
    pen.fillStyle = "#ffffff";
    pen.fillText(label, x + 6, y + 4);
  }
}

function detectFrames(current) {
  const usesVideoFrames = typeof video.requestVideoFrameCallback === "function";
  const schedule = usesVideoFrames
    ? video.requestVideoFrameCallback.bind(video)
    : requestAnimationFrame;

  function readFrame() {
    if (session !== current) return;
    current.frameRequest = schedule(readFrame);
    if (current.busy || video.readyState < HTMLMediaElement.HAVE_CURRENT_DATA) return;
    if (!usesVideoFrames && current.lastTime === video.currentTime) return;
    current.lastTime = video.currentTime;

    const scale = Math.min(1, longestEdge / Math.max(video.videoWidth, video.videoHeight));
    const width = Math.round(video.videoWidth * scale);
    const height = Math.round(video.videoHeight * scale);
    if (!width || !height) return;
    if (capture.width !== width || capture.height !== height) {
      capture.width = width;
      capture.height = height;
    }
    pixels.drawImage(video, 0, 0, width, height);
    const image = pixels.getImageData(0, 0, width, height);

    current.busy = true;
    current.frameSample = current.sample;
    current.worker.postMessage(image, [image.data.buffer]);
  }

  current.frameRequest = schedule(readFrame);
}

async function start() {
  if (!navigator.mediaDevices?.getUserMedia) {
    status.textContent = "Abre esta página con HTTPS o localhost para usar la cámara.";
    return;
  }

  const current = {};
  session = current;
  cameraButton.textContent = "Detener cámara";
  status.textContent = "Esperando permiso para usar la cámara…";
  measurement.textContent = "Medición pendiente.";

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } },
    });
    if (session !== current) {
      stream.getTracks().forEach((track) => track.stop());
      return;
    }
    current.stream = stream;
    stream.getVideoTracks()[0].addEventListener("ended", () => {
      if (session === current) stop("Se desconectó la cámara.");
    });

    video.srcObject = stream;
    preview.hidden = false;
    await video.play();
    if (session !== current) return;

    current.worker = new Worker("./detector-worker.js");
    current.worker.onerror = () => {
      if (session === current) stop("No se pudo ejecutar el detector ArUco.");
    };
    current.worker.onmessage = ({ data }) => {
      if (session !== current) return;
      current.busy = false;
      draw(data);
      const ids = data.markers.map(({ id }) => id).join(", ");
      const detectionText = `Marcadores detectados: ${ids || "ninguno"}`;
      const cameraText = `Cámara activa · ${video.videoWidth} × ${video.videoHeight} px · análisis a ${data.width} × ${data.height} px.`;
      if (detected.textContent !== detectionText) detected.textContent = detectionText;
      if (status.textContent !== cameraText) status.textContent = cameraText;
      const sample = current.sample;
      if (sample && current.frameSample === sample && performance.now() < sample.end) {
        sample.frames++;
        if (data.markers.some(({ id }) => id === referenceId)) sample.matches++;
      }
      measureButton.disabled = Boolean(sample);
    };
    detectFrames(current);
  } catch (error) {
    if (session !== current) return;
    stop(error.name === "NotAllowedError"
      ? "Permite el acceso a la cámara en tu navegador y vuelve a intentar."
      : "No se pudo abrir la cámara. Revisa que esté disponible e inténtalo de nuevo.");
  }
}

cameraButton.addEventListener("click", () => {
  if (session) stop();
  else start();
});

measureButton.addEventListener("click", () => {
  const current = session;
  if (!current || current.sample) return;
  const sample = { frames: 0, matches: 0, end: performance.now() + measurementMs };
  current.sample = sample;
  measureButton.disabled = true;
  measurement.textContent = "Midiendo durante 10 s… apunta al marcador ID 4.";
  sample.timer = setTimeout(() => {
    const fps = format.format(sample.frames / (measurementMs / 1000));
    const hits = sample.frames
      ? `${format.format(100 * sample.matches / sample.frames)} %`
      : "—";
    measurement.textContent = `${fps} FPS analizados · ID 4 en ${sample.matches} de ${sample.frames} cuadros (${hits}).`;
    current.sample = null;
    measureButton.disabled = false;
  }, measurementMs);
});

window.addEventListener("pagehide", () => stop());
document.addEventListener("visibilitychange", () => {
  if (document.hidden) stop();
});
