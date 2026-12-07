# APY-005 · ArUco in the phone browser

## Detector and sign

- Use [js-aruco2 2.0.0](https://www.npmjs.com/package/js-aruco2/v/2.0.0). The JS implementation is MIT. The OpenCV dictionary file carries its own 3-clause BSD notice. The spike serves the unmodified files from the npm release with the [upstream license notices](../../spikes/aruco/vendor/LICENSE.txt).
- Use `ARUCO_4X4_1000` in js-aruco2 and `cv2.aruco.DICT_4X4_1000` when generating signs. The ID in the dictionary is the `marker_id` in the table map. Print one black border module (`borderBits=1`) and leave at least one module of white space around it. The worker accepts exact bit matches.
- Start physical testing with a **15 cm black square** on matte paper. The included [ID 4 marker](../../spikes/aruco/marcador-4.png) should be printed at **20 cm overall**, including a 2.5 cm white margin on each side. Confirm the black square with a ruler.
- The spike prefers the rear camera and scales frames to at most 960 px on the long edge. A single frame at a time passes to the Web Worker in memory. The worker returns IDs and corners for the overlay. No frames are recorded, persisted, or uploaded. The page requests its static assets from the same origin. Stopping the camera or leaving the page releases the camera and worker.

## Run on a phone

1. Serve `spikes/aruco/` on a trusted HTTPS origin and open `index.html` on the phone. For Android with USB debugging, run `python3 -m http.server 8151 --bind 127.0.0.1 --directory spikes/aruco` on the computer, run `adb reverse tcp:8151 tcp:8151`, and open `http://localhost:8151/` on the phone.
2. Print ID 4 at the size above. Mount it flat, in even light, facing the phone. Use the rear camera with no zoom. Tap **Iniciar cámara**, grant access, and confirm that the outline shows **ID 4**.
3. Start 0.5 m from the marker and step back in 0.5 m increments. At each distance, hold the phone still and tap **Medir durante 10 s**. Record the processed FPS and the fraction of analyzed frames that contained ID 4. The app counts a frame only if it is sent to the worker and the result is received within the same 10-second window.
4. Record the farthest distance where three consecutive samples each find ID 4 in at least 90% of analyzed frames. Record the median processed FPS of those three samples at that distance. Repeat on the team's phones and record the model, OS, browser version, camera and analysis resolutions, angle and lighting. Record angled or dim-light runs separately.

## Physical measurements

Dylan tested one team phone, an iPhone 15 running Safari on iOS 27.2.1, with its rear camera at 1× (720×1280 capture, 540×960 analysis). He used an indoor lamp and a printed ID 4 marker with a 15 cm black square. Distances were estimated by eye. Reported processing throughput was **29.5 FPS**.

| Approximate distance | Marker angle | ID 4 hit rate |
| ---: | --- | --- |
| 4 m | Head-on | 100% (earlier run 92.5%, 273/295 frames) |
| 4.5 m | Head-on | 100% |
| 5 m | Head-on | 84% (246/293 frames) |
| 4.5 m | 60° | 84.7% (250/295 frames) |
| 5 m | 70° | 80% (236/295 frames) |

The farthest reported run with at least 90% detection was approximately **4.5 m head-on**. The team reported one result at that distance. The protocol above calls for three consecutive qualifying samples to confirm the range and calculate a median FPS.
