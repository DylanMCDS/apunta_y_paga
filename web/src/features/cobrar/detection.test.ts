import { describe, expect, it } from "vitest";

import { markerPolygon, resolveDetection } from "./detection";

const mesa = { lugar_id: 12, marker_id: 4, nombre: "Mesa 4" };
const frame = {
  width: 400,
  height: 200,
  markers: [{
    id: 4,
    corners: [
      { x: 100, y: 50 }, { x: 260, y: 40 },
      { x: 280, y: 170 }, { x: 90, y: 160 },
    ],
  }],
};

describe("Cobrar camera detection", () => {
  it("resolves_marker_to_mesa_4_overlay", () => {
    expect(resolveDetection(frame, [mesa])).toEqual({
      mesa,
      bounds: { left: 22.5, top: 20, width: 47.5, height: 65 },
    });
  });

  it("ignores_marker_not_in_business_map", () => {
    expect(resolveDetection(frame, [{ ...mesa, marker_id: 19 }])).toBeNull();
  });

  it("overlay_hugs_marker_corners", () => {
    expect(markerPolygon(frame, 4)).toBe("100,50 260,40 280,170 90,160");
    expect(markerPolygon(frame, 19)).toBeNull();
  });
});
