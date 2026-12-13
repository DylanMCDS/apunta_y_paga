import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { collectSlots, mesaTabs, tableActions } from "../../lib/ui/slots";
import { MesaPage } from "./MesaPage";

const joined = {
  negocio: "El Fogón",
  lugar: "Mesa 4",
  sesion_id: 1,
  estado: "ABIERTA",
  participante_id: 7,
  demo_data: true,
  cuenta: { lineas: [], subtotal_cents: 10000 },
};

const json = (body: unknown) => new Response(JSON.stringify(body));

beforeEach(() => {
  vi.stubGlobal("WebSocket", class { close() {} } as unknown as typeof WebSocket);
});
afterEach(() => vi.unstubAllGlobals());

test("mesa_dividir_tab_uses_cuenta_flow", async () => {
  const fetchMock = vi.fn(async () => json(joined));
  vi.stubGlobal("fetch", fetchMock);
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Dividir" }));
  // the real APY-013 flow: ask for the bill with tip, not a local equal-split guess
  expect(await screen.findByRole("button", { name: "Pedir la cuenta" })).toBeInTheDocument();
  await vi.waitFor(() =>
    expect(fetchMock.mock.calls.map((c) => String((c as unknown[])[0]))).toContain("/api/sesiones/1/cuenta?propina_pct=10&modo=partes_iguales"),
  );
});

test("mesa_pagar_tab_links_to_pago_page", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => json(joined)));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Pagar" }));
  expect(screen.getByRole("link", { name: /Ir a pagar/ })).toHaveAttribute("href", "/pago/1?participante=7");
});

test("slots_discover_feature_files", () => {
  const mods = {
    "../../features/b/mesaTab.tsx": { mesaTab: { id: "b", label: "B", order: 20 } },
    "../../features/a/mesaTab.tsx": { mesaTab: { id: "a", label: "A", order: 10 } },
    "../../features/c/mesaTab.tsx": { other: 1 }, // no export: ignored, never a crash
  };
  expect(collectSlots<{ id: string }>(mods, "mesaTab").map((s) => s.id)).toEqual(["a", "b"]);
  // the real glob finds the feature files that exist today
  expect(mesaTabs.map((t) => t.id)).toEqual(expect.arrayContaining(["dividir", "pagar"]));
  expect(tableActions.map((a) => a.id)).toEqual(expect.arrayContaining(["tomar-pedido"]));
});
