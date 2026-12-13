// N1 compass pointing core (APY-043). Pure TS: heading → candidate tables on the floor plan.
// Plan coordinates: x grows east, y grows DOWN, so north (0°) is -y.

export type Point = { x: number; y: number };
export type MesaPos = { lugar_id: number; nombre: string; x: number; y: number; cuentaPedida?: boolean };
export type CompassConfig = { origin: Point; offset: number; rotacionPlano: number };
export type Candidate = MesaPos & { delta: number; score: number };

export const TABLE_RADIUS = 1.5; // half-size of a table in plan units: sets its angular width wi
export const W_MIN = 8; // degrees: a far table is never narrower than this
export const UMBRAL = 1; // score under 1 = heading inside the table's angular width
export const MARGEN = 2; // second must score more than margen× the first for a single answer

export const norm360 = (a: number): number => ((a % 360) + 360) % 360;
export const angDiff = (a: number, b: number): number => {
  const d = Math.abs(norm360(a) - norm360(b));
  return d > 180 ? 360 - d : d;
};

/** Bearing from `from` to `to`, degrees clockwise from north. */
export function bearingTo(from: Point, to: Point): number {
  return norm360((Math.atan2(to.x - from.x, -(to.y - from.y)) * 180) / Math.PI);
}

/** θ = heading − offset − rotación_plano; score_i = Δi / max(wi, w_min). */
export function pickCandidates(mesas: MesaPos[], heading: number, cfg: CompassConfig): Candidate[] {
  const theta = norm360(heading - cfg.offset - cfg.rotacionPlano);
  const ranked = mesas
    .map((m): Candidate => {
      const delta = angDiff(theta, bearingTo(cfg.origin, m));
      const dist = Math.max(Math.hypot(m.x - cfg.origin.x, m.y - cfg.origin.y), 1e-6);
      const w = (2 * Math.atan(TABLE_RADIUS / dist) * 180) / Math.PI;
      return { ...m, delta, score: delta / Math.max(w, W_MIN) };
    })
    .sort((a, b) => a.score - b.score);
  // a table that asked for the bill ranks first when the phone roughly points at it
  // (score < 1.5) or when it is already one of the two best candidates
  const prio = new Map(
    ranked.map((m, i) => [m, m.cuentaPedida && (m.score < UMBRAL * 1.5 || i < 2) ? 0 : 1]),
  );
  ranked.sort((a, b) => prio.get(a)! - prio.get(b)! || a.score - b.score);
  const [first, second] = ranked;
  if (!first) return [];
  if (!second) return [first];
  const single = first.score < UMBRAL && second.score / Math.max(first.score, 1e-6) > MARGEN;
  return single ? [first] : [first, second];
}

type IOSEvent = { requestPermission?: () => Promise<string> };

/** iOS needs DeviceOrientationEvent.requestPermission() from a user gesture; elsewhere there is nothing to ask. */
export async function requestHeadingPermission(ev: IOSEvent): Promise<"granted" | "denied"> {
  if (typeof ev.requestPermission !== "function") return "granted";
  try {
    return (await ev.requestPermission()) === "granted" ? "granted" : "denied";
  } catch {
    return "denied";
  }
}

/** Heading from a deviceorientation(absolute) event: iOS webkitCompassHeading, Android alpha (counter-clockwise → clockwise). */
export function headingFromEvent(e: { webkitCompassHeading?: number; alpha?: number | null; absolute?: boolean }): number | null {
  if (typeof e.webkitCompassHeading === "number") return norm360(e.webkitCompassHeading);
  // a relative alpha (absolute !== true) is not a compass heading: ignore it so it cannot contaminate the absolute one
  if (e.absolute === true && typeof e.alpha === "number") return norm360(360 - e.alpha);
  return null;
}

/** ~200 ms moving average on the circle (so 359° and 1° average to 0°, not 180°). */
export class HeadingSmoother {
  private buf: { t: number; h: number }[] = [];
  private windowMs: number;
  constructor(windowMs = 200) {
    this.windowMs = windowMs;
  }
  push(h: number, t: number): number {
    this.buf.push({ t, h });
    this.buf = this.buf.filter((s) => t - s.t <= this.windowMs);
    const sx = this.buf.reduce((s, b) => s + Math.sin((b.h * Math.PI) / 180), 0);
    const sy = this.buf.reduce((s, b) => s + Math.cos((b.h * Math.PI) / 180), 0);
    return norm360((Math.atan2(sx, sy) * 180) / Math.PI);
  }
}
