import demoBill from "../../../../app/fixtures/cuenta.json";
import demoMap from "../../../../app/fixtures/mapa.json";
import { estadoDeSesion, type MesaEnMapa, type Parte } from "../../lib/ui";

export type Table = MesaEnMapa & {
  marker_id: number | null;
  sesion_id: number | null;
  total_cents: number;
  participantes: {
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
      total_cents: hasBill ? demoBill.total_cents : 0,
      participantes: hasBill ? demoBill.partes.map((parte) => ({
        nombre: parte.nombre,
        monto_cents: parte.monto_cents + parte.propina_cents,
        pagado: false,
        cobro_estado: null,
      })) : [],
    };
  }),
};

export function chargeParts(table: Table): Parte[] {
  return table.participantes.map((person) => ({
    nombre: person.nombre,
    monto_cents: person.monto_cents,
    estado: person.pagado ? "pagado" : person.cobro_estado === "ENVIADO" ? "enviado" : "pendiente",
  }));
}
