import { describe, expect, it, vi } from "vitest";

import { bearingTo, headingFromEvent, pickCandidates, requestHeadingPermission, type MesaPos } from "./compass";

// Observer at (0,0) on the floor plan; plano y grows downward, so "north" (0°) is -y and east (90°) is +x.
const mesas: MesaPos[] = [
  { lugar_id: 1, nombre: "Mesa 1", x: 0, y: -10 }, // north
  { lugar_id: 2, nombre: "Mesa 2", x: 10, y: 0 }, // east
  { lugar_id: 3, nombre: "Mesa 3", x: 0, y: 10 }, // south
];
const cfg = { origin: { x: 0, y: 0 }, offset: 0, rotacionPlano: 0 };

describe("bearingTo", () => {
  it("measures clockwise from north", () => {
    expect(bearingTo({ x: 0, y: 0 }, { x: 0, y: -10 })).toBeCloseTo(0);
    expect(bearingTo({ x: 0, y: 0 }, { x: 10, y: 0 })).toBeCloseTo(90);
    expect(bearingTo({ x: 0, y: 0 }, { x: 0, y: 10 })).toBeCloseTo(180);
  });
});

describe("pickCandidates", () => {
  it("picks_single_table_in_heading", () => {
    const r = pickCandidates(mesas, 92, cfg);
    expect(r.map((c) => c.lugar_id)).toEqual([2]);
  });

  it("ambiguous_heading_returns_two_candidates", () => {
    const close: MesaPos[] = [
      { lugar_id: 1, nombre: "Mesa 1", x: 10, y: -2 },
      { lugar_id: 2, nombre: "Mesa 2", x: 10, y: 2 },
      { lugar_id: 3, nombre: "Mesa 3", x: -10, y: 0 },
    ];
    const r = pickCandidates(close, 90, cfg);
    expect(r).toHaveLength(2);
    expect(r.map((c) => c.lugar_id).sort()).toEqual([1, 2]);
  });

  it("cuenta_pedida_table_is_preferred", () => {
    const close: MesaPos[] = [
      { lugar_id: 1, nombre: "Mesa 1", x: 10, y: -2 },
      { lugar_id: 2, nombre: "Mesa 2", x: 10, y: 2, cuentaPedida: true },
    ];
    // heading is slightly closer to mesa 1, yet the table that asked for the bill ranks first
    const r = pickCandidates(close, 85, cfg);
    expect(r[0].lugar_id).toBe(2);
  });

  it("applies offset and plan rotation: heading minus offset minus rotacion_plano", () => {
    const r = pickCandidates(mesas, 130, { ...cfg, offset: 20, rotacionPlano: 20 });
    expect(r.map((c) => c.lugar_id)).toEqual([2]);
  });
});

describe("headingFromEvent", () => {
  it("ignores_relative_alpha_and_uses_absolute_or_ios_heading", () => {
    expect(headingFromEvent({ alpha: 0, absolute: false })).toBeNull();
    expect(headingFromEvent({ alpha: 270, absolute: true })).toBeCloseTo(90);
    expect(headingFromEvent({ webkitCompassHeading: 45, alpha: 0, absolute: false })).toBeCloseTo(45);
  });
});

describe("requestHeadingPermission", () => {
  it("ios_requires_permission_gesture", async () => {
    const req = vi.fn().mockResolvedValue("granted");
    expect(await requestHeadingPermission({ requestPermission: req })).toBe("granted");
    expect(req).toHaveBeenCalledTimes(1);
    // no requestPermission (Android/desktop): nothing to ask
    expect(await requestHeadingPermission({})).toBe("granted");
    // denied stays denied
    expect(await requestHeadingPermission({ requestPermission: vi.fn().mockResolvedValue("denied") })).toBe("denied");
  });
});

describe("bill-request priority", () => {
  it("ranks the cuentaPedida table first when it is the second of two candidates", () => {
    const two: MesaPos[] = [
      { lugar_id: 1, nombre: "Mesa 1", x: 10, y: 4 },
      { lugar_id: 2, nombre: "Mesa 2", x: 10, y: 5, cuentaPedida: true },
    ];
    expect(pickCandidates(two, 90, cfg).map((c) => c.lugar_id)).toEqual([2, 1]);
  });
});
