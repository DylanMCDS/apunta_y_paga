import type { MesaEnMapa } from "../VenueMap";

// demo_data: true · the El Fogón case of IDEA.md §3 (mirrors app/fixtures/mapa.json and cuenta.json).
// Used only by the locked reference screens; features read the real API.
export const DEMO_DATA = true;

export const MESAS: MesaEnMapa[] = [
  { lugar_id: 1, nombre: "Mesa 1", plano_x: 10, plano_y: 10, estado: "libre" },
  { lugar_id: 2, nombre: "Mesa 2", plano_x: 40, plano_y: 10, estado: "comiendo", detalle: "3 personas" },
  { lugar_id: 3, nombre: "Mesa 3", plano_x: 70, plano_y: 10, estado: "pagado", detalle: "Liquidada" },
  { lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, estado: "cuenta", detalle: "$184.00 · ÷2" },
  { lugar_id: 5, nombre: "Mesa 5", plano_x: 40, plano_y: 50, estado: "cobrando", detalle: "1 de 2" },
  { lugar_id: 6, nombre: "Mesa 6", plano_x: 70, plano_y: 50, estado: "libre" },
];

export const LINEAS = [
  { nombre: "Taco al pastor", cantidad: 4, subtotal_cents: 11200 },
  { nombre: "Taco de suadero", cantidad: 2, subtotal_cents: 6000 },
  { nombre: "Horchata grande", cantidad: 1, subtotal_cents: 800 },
  { nombre: "Jarrito", cantidad: 1, subtotal_cents: 400 },
];

export const CUENTA = { subtotal_cents: 18400, propina_pct: 10, propina_cents: 1840, total_cents: 20240 };

export const PARTES = [
  { nombre: "Ana", monto_cents: 10120, estado: "pendiente" as const },
  { nombre: "Luis", monto_cents: 10120, estado: "pendiente" as const },
];
