import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { mesaTab } from "./mesaTab";

const Tab = mesaTab.Component;
const ctx = { sesionId: 7, participanteId: 2, total_cents: 30000, cobro: null };

function cargos(estado: string, asignado_a: number[] = [1]) {
  return {
    estado,
    participantes: [{ id: 1, nombre: "Ana" }, { id: 2, nombre: "Beto" }],
    lineas: [
      { id: 10, nombre: "Tacos al pastor", cantidad: 2, subtotal_cents: 20000, asignado_a },
      { id: 11, nombre: "Agua de jamaica", cantidad: 1, subtotal_cents: 10000, asignado_a: [] as number[] },
    ],
  };
}

function stub(body: unknown) {
  const calls: { url: string; init?: RequestInit }[] = [];
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    calls.push({ url, init });
    if (init?.method === "PATCH") return Response.json({ cargo_id: 10, participante_ids: [1, 2] });
    return Response.json(body);
  });
  return calls;
}

beforeEach(() => {
  vi.stubGlobal("WebSocket", class { onopen = null; onmessage = null; onclose = null; close() {} });
});
afterEach(() => vi.unstubAllGlobals());

test("toggling_line_patches_assignment", async () => {
  const calls = stub(cargos("ABIERTA"));
  render(<Tab {...ctx} />);
  const toggle = await screen.findByRole("switch", { name: "Es mío: Tacos al pastor" });
  expect(toggle).toHaveAttribute("aria-checked", "false");
  fireEvent.click(toggle);
  await waitFor(() => expect(calls.some((c) => c.init?.method === "PATCH")).toBe(true));
  const patch = calls.find((c) => c.init?.method === "PATCH")!;
  expect(patch.url).toBe("/api/cargos/10/asignacion");
  expect(JSON.parse(String(patch.init!.body))).toEqual({ participante_ids: [1, 2] });
});

test("lines_lock_when_cobrando", async () => {
  stub(cargos("COBRANDO"));
  render(<Tab {...ctx} />);
  const toggle = await screen.findByRole("switch", { name: "Es mío: Tacos al pastor" });
  expect(toggle).toBeDisabled();
  expect(screen.getByText(/ya no admite cambios/i)).toBeInTheDocument();
});

test("shows_own_running_amount", async () => {
  stub(cargos("ABIERTA", [1, 2]));
  render(<Tab {...ctx} />);
  // Beto (me) shares the tacos with Ana: 20000 / 2 = $100.00; the drink is unassigned
  const mine = await screen.findByTestId("mi-parte");
  expect(mine).toHaveTextContent("$100.00");
  expect(screen.getByTestId("parte-1")).toHaveTextContent("$100.00");
});
