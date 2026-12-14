import demoBill from "../../../../app/fixtures/cuenta.json";
import demoMap from "../../../../app/fixtures/mapa.json";
import { estadoDeSesion, pesos, type MesaEnMapa, type Parte } from "../../lib/ui";

export type Table = MesaEnMapa & {
  marker_id: number | null;
  sesion_id: number | null;
  total_cents: number;
  participantes: {
    participante_id?: number; // the sample map has none: it never charges
    nombre: string;
    monto_cents: number;
    pagado: boolean;
    cobro_estado: string | null;
  }[];
};

export type BusinessMap = { mesas: Table[]; demo_data?: boolean };

export const sampleMap: BusinessMap = {
  demo_data: true,
  mesas: demoMap.lugares.map((lugar) => {
    const hasBill = lugar.sesion_id === demoBill.sesion_id;
    return {
      lugar_id: lugar.lugar_id,
      nombre: lugar.nombre,
      plano_x: lugar.plano_x,
      plano_y: lugar.plano_y,
      marker_id: lugar.marker_id,
      sesion_id: lugar.sesion_id,
      estado: estadoDeSesion(lugar.estado),
      total_cents: hasBill ? demoBill.subtotal_cents : 0,
      participantes: hasBill ? demoBill.partes.map((parte) => ({
        nombre: parte.nombre,
        monto_cents: parte.monto_cents + parte.propina_cents,
        pagado: false,
        cobro_estado: null,
      })) : [],
    };
  }),
};

/** Tip of the demo bill (cuenta fixture, propina_pct 10). The mapa does not return the session's pct yet. */
const PRE_CHARGE_TIP_PCT = 10;

/** Equal split of total + tip; leftover cents go to the first participant (same rule as app/services/money.py split). */
export function splitBillCents(totalCents: number, tipPct: number, participants: number): number[] {
  if (participants <= 0) return [];
  const tip = Math.floor((totalCents * tipPct + 50) / 100);
  const grand = totalCents + tip;
  const base = Math.floor(grand / participants);
  const leftover = grand - base * participants;
  return Array.from({ length: participants }, (_, index) => base + (index === 0 ? leftover : 0));
}

/**
 * Per-person amounts for the charge card. Workaround for APY-011 request 241: mapa.py sums Cobro rows, so before the
 * first cobro every monto_cents is 0 and the split is computed here. Delete this once the server returns the split;
 * server amounts, when any is non-zero, always win.
 */
export function displayAmounts(table: Table): number[] {
  const beforeFirstCobro = table.participantes.length > 0 &&
    table.participantes.every((person) => person.monto_cents === 0 && person.cobro_estado === null && !person.pagado);
  if (!beforeFirstCobro) return table.participantes.map((person) => person.monto_cents);
  return splitBillCents(table.total_cents, PRE_CHARGE_TIP_PCT, table.participantes.length);
}

/** Card header: total = sum of the people's rows; the secondary line shows subtotal and tip as amounts (tip = total - subtotal). */
export function chargeSummary(table: Table): { total_cents: number; nota: string } {
  const total_cents = displayAmounts(table).reduce((sum, cents) => sum + cents, 0);
  const subtotal_cents = table.total_cents;
  return { total_cents, nota: `Subtotal ${pesos(subtotal_cents)} · Propina ${pesos(total_cents - subtotal_cents)}` };
}

export function chargeParts(table: Table): Parte[] {
  const amounts = displayAmounts(table);
  return table.participantes.map((person, index) => ({
    nombre: person.nombre,
    monto_cents: amounts[index],
    estado: person.pagado ? "pagado" : person.cobro_estado === "ENVIADO" ? "enviado" : "pendiente",
  }));
}
