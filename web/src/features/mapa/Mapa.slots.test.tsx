import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Mapa, type MesaApi } from "./Mapa";

const mesa: MesaApi = {
  lugar_id: 4,
  nombre: "Mesa 4",
  plano_x: 40,
  plano_y: 10,
  marker_id: 4,
  estado: "cobrando",
  sesion_id: 9,
  sesion_estado: "PARCIAL",
  total_cents: 10120,
  pagado_cents: 0,
  participantes: [],
};

afterEach(() => vi.unstubAllGlobals());

test("table_panel_links_to_mesero_and_cobrar", async () => {
  vi.stubGlobal("WebSocket", class { close() {} } as unknown as typeof WebSocket);
  vi.stubGlobal(
    "fetch",
    // URL-aware: the pedidos panel slot also calls fetch; only /negocio/mapa gets the map body.
    vi.fn(async (url: string) =>
      String(url).includes("/negocio/mapa")
        ? new Response(JSON.stringify({ negocio_id: 1, mesas: [mesa] }))
        : new Response(JSON.stringify([]), { status: 403 }),
    ),
  );
  render(<Mapa />);

  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4: Cobrando/ }));
  expect(await screen.findByRole("link", { name: "Tomar pedido" })).toHaveAttribute("href", "/mesero/9");
  expect(screen.getByRole("link", { name: "Cobrar" })).toHaveAttribute("href", "/cobrar");
});
