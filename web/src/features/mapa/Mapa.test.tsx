import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Mapa, type MesaApi } from "./Mapa";

let sockets: FakeSocket[] = [];

class FakeSocket {
  constructor() {
    sockets.push(this);
  }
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
  vi.stubGlobal(
    "fetch",
    // URL-aware: the pedidos panel slot also calls fetch; only /negocio/mapa gets the map body.
    vi.fn(async (url: string) =>
      String(url).includes("/negocio/mapa")
        ? new Response(JSON.stringify({ negocio_id: 1, mesas }))
        : new Response(JSON.stringify([]), { status: 403 }),
    ),
  );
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

test("a slow older refresh never rolls a table back over a newer one", async () => {
  sockets = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  const body = (estado: MesaApi["estado"]) =>
    new Response(JSON.stringify({ negocio_id: 1, mesas: [mesa(4, { estado, sesion_id: 9 })] }));
  const pending: Array<(r: Response) => void> = [];
  let mapaCalls = 0;
  const fetchMock = vi.fn((url: string) => {
    if (!String(url).includes("/negocio/mapa")) return Promise.resolve(new Response(JSON.stringify([]), { status: 403 }));
    mapaCalls += 1;
    if (mapaCalls === 1) return Promise.resolve(body("libre"));
    return new Promise<Response>((res) => pending.push(res));
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Mapa />);
  await screen.findByRole("button", { name: /Mesa 4: Libre/ });
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cuenta_pedida" }) }));
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cobro_pagado" }) }));
  await vi.waitFor(() => expect(pending).toHaveLength(2));
  await act(async () => pending[1](body("pagado")));
  await screen.findByRole("button", { name: /Mesa 4: Pagado/ });
  await act(async () => pending[0](body("cuenta")));
  expect(screen.getByRole("button", { name: /Mesa 4: Pagado/ })).toBeInTheDocument();
});

test("a websocket reconnect refetches the map even without a new event", async () => {
  sockets = [];
  vi.stubGlobal("WebSocket", FakeSocket);
  const body = (estado: MesaApi["estado"]) =>
    new Response(JSON.stringify({ negocio_id: 1, mesas: [mesa(4, { estado, sesion_id: 9 })] }));
  let mapaCalls = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      if (!String(url).includes("/negocio/mapa")) return new Response(JSON.stringify([]), { status: 403 });
      mapaCalls += 1;
      return mapaCalls === 1 ? body("cuenta") : body("pagado");
    }),
  );
  render(<Mapa />);
  await screen.findByRole("button", { name: /Mesa 4: Pidió la cuenta/ });
  act(() => sockets[0].onopen?.());
  act(() => sockets[0].onclose?.());
  act(() => sockets[0].onopen?.());
  await screen.findByRole("button", { name: /Mesa 4: Pagado/ });
});
