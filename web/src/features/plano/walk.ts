// Walk-the-venue maths (APY-082). Pure: the component feeds it steps and heading.
// Plan units are 0..100 on both axes; ANCHO_M metres span the plan, so one metre is UNIDADES_POR_M units.

export const ANCHO_M = 20;
export const UNIDADES_POR_M = 100 / ANCHO_M;
export const PASO_M = 0.7;

export type Punto = { x: number; y: number };

const clamp = (n: number) => Math.min(100, Math.max(0, n));

/** Heading 0 = up (north) on the plan, 90 = right (east). Returns the point after `pasos` steps, clamped to the plan. */
export function avanzarExacto(desde: Punto, pasos: number, rumboGrados: number): Punto {
  const d = pasos * PASO_M * UNIDADES_POR_M;
  const r = (rumboGrados * Math.PI) / 180;
  return { x: clamp(desde.x + Math.sin(r) * d), y: clamp(desde.y - Math.cos(r) * d) };
}

export function avanzar(desde: Punto, pasos: number, rumboGrados: number): Punto {
  const p = avanzarExacto(desde, pasos, rumboGrados);
  return { x: Math.round(p.x), y: Math.round(p.y) };
}

export type Pasos = { cuenta: number; ultimoMs: number };

/** Peak detector on the acceleration magnitude (m/s², gravity included): one step per crossing, at most one per 300 ms. */
export function contarPaso(estado: Pasos, magnitud: number, ahoraMs: number): Pasos {
  if (magnitud > 11.5 && ahoraMs - estado.ultimoMs > 300) return { cuenta: estado.cuenta + 1, ultimoMs: ahoraMs };
  return estado;
}
