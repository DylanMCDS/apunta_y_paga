import type { KeyboardEvent } from "react";

// Isometric venue map (static SVG): the still rendering for no WebGL or reduced motion (R3 override).
// VenueMap.tsx picks it or the three.js stage (VenueStage.tsx). Colors come only from tokens.

export type EstadoMesa = "libre" | "comiendo" | "cuenta" | "cobrando" | "pagado";

export type MesaEnMapa = {
  lugar_id: number;
  nombre: string;
  plano_x: number; // 0..100 on the floor plan
  plano_y: number;
  estado: EstadoMesa;
  detalle?: string; // short line under the name: "2 personas", "$184.00 · dividida 2"
};

export const ESTADO_LABEL: Record<EstadoMesa, string> = {
  libre: "Libre",
  comiendo: "Comiendo",
  cuenta: "Pidió la cuenta",
  cobrando: "Cobrando",
  pagado: "Pagado",
};

export const ESTADO_VAR: Record<EstadoMesa, string> = {
  libre: "--st-libre",
  comiendo: "--st-comiendo",
  cuenta: "--st-cuenta",
  cobrando: "--st-cobrando",
  pagado: "--st-pagado",
};

/** Session state from the API (APY-002 SesionT.estado) → map state. null = no open session. */
export function estadoDeSesion(estado: string | null | undefined): EstadoMesa {
  switch (estado) {
    case "ABIERTA":
      return "comiendo";
    case "CUENTA_PEDIDA":
      return "cuenta";
    case "COBRANDO":
    case "PARCIAL":
      return "cobrando";
    case "PAGADA":
    case "CERRADA":
      return "pagado";
    default:
      return "libre";
  }
}

// Isometric projection: plan units → screen units.
const K = 5.2;
const C = Math.cos(Math.PI / 6);
function iso(x: number, y: number, z = 0): [number, number] {
  return [(x - y) * C * K, (x + y) * 0.5 * K - z * K];
}
const pts = (p: [number, number][]) => p.map(([a, b]) => `${a.toFixed(1)},${b.toFixed(1)}`).join(" ");

function Box({ x, y, w, d, h, fill }: { x: number; y: number; w: number; d: number; h: number; fill: string }) {
  const top = pts([iso(x, y, h), iso(x + w, y, h), iso(x + w, y + d, h), iso(x, y + d, h)]);
  const left = pts([iso(x, y + d, h), iso(x + w, y + d, h), iso(x + w, y + d, 0), iso(x, y + d, 0)]);
  const right = pts([iso(x + w, y, h), iso(x + w, y + d, h), iso(x + w, y + d, 0), iso(x + w, y, 0)]);
  return (
    <g>
      <polygon points={left} fill={fill} />
      <polygon points={left} fill="var(--text)" opacity={0.16} />
      <polygon points={right} fill={fill} />
      <polygon points={right} fill="var(--text)" opacity={0.3} />
      <polygon points={top} fill={fill} />
    </g>
  );
}

function Stool({ x, y }: { x: number; y: number }) {
  const [cx, cy] = iso(x, y, 2.4);
  const [, by] = iso(x, y, 0);
  return (
    <g>
      <rect x={cx - 0.35 * K} y={cy} width={0.7 * K} height={by - cy} fill="var(--wall)" />
      <ellipse cx={cx} cy={cy} rx={1.5 * K * C} ry={0.75 * K} fill="var(--wall)" />
      <ellipse cx={cx} cy={cy} rx={1.5 * K * C} ry={0.75 * K} fill="var(--text)" opacity={0.08} />
    </g>
  );
}

const W = 100; // floor width (plan units)
const D = 78; // floor depth
const TW = 14; // table width
const TD = 10; // table depth

export function VenueMapStill({
  mesas,
  seleccion,
  onSelect,
  className,
}: {
  mesas: MesaEnMapa[];
  seleccion?: number | null;
  onSelect?: (lugarId: number) => void;
  className?: string;
}) {
  const floor = pts([iso(0, 0), iso(W, 0), iso(W, D), iso(0, D)]);
  const [minX] = iso(0, D);
  const [maxX] = iso(W, 0);
  const [, minY] = iso(0, 0, 18);
  const [, maxY] = iso(W, D);
  const pad = 14;
  const viewBox = `${(minX - pad).toFixed(0)} ${(minY - pad).toFixed(0)} ${(maxX - minX + pad * 2).toFixed(0)} ${(maxY - minY + pad * 2).toFixed(0)}`;
  // painter's order: back (small x+y) first
  const ordered = [...mesas].sort((a, b) => a.plano_x + a.plano_y - (b.plano_x + b.plano_y));
  const key = (id: number) => (e: KeyboardEvent) => {
    if (e.key === "Enter" || e.key === " ") {
      e.preventDefault();
      onSelect?.(id);
    }
  };

  return (
    <svg viewBox={viewBox} role="group" aria-label="Mapa del local" className={className} style={{ width: "100%", height: "auto", maxHeight: "calc(100svh - 330px)", minHeight: 260 }}>
      <polygon points={floor} fill="var(--floor)" stroke="var(--line)" strokeWidth={1} />
      {/* low cut-away walls on the two back edges, the door on the left wall */}
      <Box x={0} y={-2} w={W} d={2} h={6} fill="var(--wall)" />
      <Box x={-2} y={0} w={2} d={30} h={6} fill="var(--wall)" />
      <Box x={-2} y={44} w={2} d={D - 44} h={6} fill="var(--wall)" />
      <text {...textAt(iso(-8, 37, 0))} className="hidden md:inline" fontSize={14} fill="var(--text-2)" textAnchor="middle">
        Entrada
      </text>
      {/* bar counter along the back wall */}
      <Box x={60} y={2} w={36} d={6} h={7} fill="var(--wall)" />
      <text {...textAt(iso(78, 5, 9))} className="hidden md:inline" fontSize={14} fill="var(--text-2)" textAnchor="middle">
        Barra
      </text>

      {ordered.map((m) => {
        const x = m.plano_x * 0.82 + 4;
        const y = m.plano_y * 0.82 + 14;
        const sel = seleccion === m.lugar_id;
        const fill = `var(${ESTADO_VAR[m.estado]})`;
        const [lx, ly0] = iso(x + TW / 2, y + TD / 2, 13);
        const ly = ly0 - 26; // label sits above the tabletop, not on it
        return (
          <g
            key={m.lugar_id}
            role="button"
            tabIndex={0}
            aria-pressed={sel}
            aria-label={`${m.nombre}: ${ESTADO_LABEL[m.estado]}${m.detalle ? `, ${m.detalle}` : ""}`}
            onClick={() => onSelect?.(m.lugar_id)}
            onKeyDown={key(m.lugar_id)}
            style={{ cursor: onSelect ? "pointer" : undefined, outline: "none" }}
            className={m.estado === "cuenta" ? "aya-blink" : undefined}
          >
            <Stool x={x + 3} y={y - 3} />
            <Stool x={x + TW - 3} y={y - 3} />
            <Stool x={x - 3} y={y + TD / 2} />
            <Box x={x} y={y} w={TW} d={TD} h={5} fill={fill} />
            <Stool x={x + 3} y={y + TD + 3} />
            <Stool x={x + TW - 3} y={y + TD + 3} />
            {sel && (
              <polygon
                points={pts([iso(x - 1.5, y - 1.5, 5), iso(x + TW + 1.5, y - 1.5, 5), iso(x + TW + 1.5, y + TD + 1.5, 5), iso(x - 1.5, y + TD + 1.5, 5)])}
                fill="none"
                stroke="var(--text)"
                strokeWidth={2}
              />
            )}
            {/* wide: name + detail label (sizes in viewBox units, ≈12px rendered at 1280) */}
            <g className="hidden md:inline">
              <rect x={lx - 58} y={ly - 22} width={116} height={m.detalle ? 46 : 28} rx={8} fill="var(--surface)" stroke="var(--line)" />
              <text x={lx} y={ly - 2} fontSize={16} fontWeight={600} fill="var(--text)" textAnchor="middle">
                {m.nombre}
              </text>
              {m.detalle && (
                <text x={lx} y={ly + 16} fontSize={14} fill="var(--text-2)" textAnchor="middle" className="tnum">
                  {m.detalle}
                </text>
              )}
            </g>
            {/* narrow: the table number only, big enough to read at 390 */}
            <g className="md:hidden">
              <circle cx={lx} cy={ly} r={22} fill="var(--surface)" stroke="var(--line)" strokeWidth={2} />
              <text x={lx} y={ly + 11} fontSize={30} fontWeight={700} fill="var(--text)" textAnchor="middle" className="tnum">
                {m.lugar_id}
              </text>
            </g>
          </g>
        );
      })}
    </svg>
  );
}

function textAt([x, y]: [number, number]) {
  return { x, y };
}
