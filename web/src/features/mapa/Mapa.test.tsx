import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Mapa, type MesaApi } from "./Mapa";

class FakeSocket {
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  close() {}
}

const mesa = (n: number, extra: Partial<MesaApi> = {}): MesaApi => ({
  lugar_id: n,
  nombre: `Mesa ${n}`,
  plano_x: 10 * n,
  plano_y: 10,
  marker_id: n,
  estado: "libre",
  sesion_id: null,
  sesion_estado: null,
  total_cents: 0,
  pagado_cents: 0,
  participantes: [],
  ...extra,
});

function stub(mesas: MesaApi[]) {
  vi.stubGlobal("WebSocket", FakeSocket);
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ negocio_id: 1, mesas }))));
}

afterEach(() => vi.unstubAllGlobals());

test("opens the charge card of a table with per-person paid state", async () => {
  stub([
    mesa(1),
    mesa(4, {
      estado: "cobrando",
      sesion_id: 9,
      sesion_estado: "PARCIAL",
      total_cents: 10120,
      pagado_cents: 5060,
      participantes: [
        { participante_id: 1, nombre: "Ana", monto_cents: 5060, cobro_estado: "PAGADO", pagado: true },
        { participante_id: 2, nombre: "Luis", monto_cents: 5060, cobro_estado: "ENVIADO", pagado: false },
      ],
    }),
  ]);
  render(<Mapa />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4: Cobrando/ }));
  expect(await screen.findByText(/Pagado · CoDi/)).toBeInTheDocument();
  expect(screen.getByText("Enviado al banco")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: /Cobrar a todos/ })).toBeEnabled();
});

test("a fully paid table reads liquidada", async () => {
  stub([
    mesa(4, {
      estado: "pagado",
      sesion_id: 9,
      sesion_estado: "PAGADA",
      total_cents: 5060,
      pagado_cents: 5060,
      participantes: [{ participante_id: 1, nombre: "Ana", monto_cents: 5060, cobro_estado: "PAGADO", pagado: true }],
    }),
  ]);
  render(<Mapa />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4: Pagado/ }));
  expect(await screen.findByRole("button", { name: "Mesa liquidada" })).toBeDisabled();
});
