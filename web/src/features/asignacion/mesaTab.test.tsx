import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { mesaTab, partes } from "./mesaTab";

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
  // Beto (me) shares the tacos with Ana: 20000 / 2 = $100.00; the unassigned drink splits among
  // everyone like the bill does: +$50.00 each
  const mine = await screen.findByTestId("mi-parte");
  expect(mine).toHaveTextContent("$150.00");
  expect(screen.getByTestId("parte-1")).toHaveTextContent("$150.00");
});

test("running_amount_matches_billing_allocation", () => {
  const l = (id: number, subtotal_cents: number, asignado_a: number[]) => ({
    id, nombre: "x", cantidad: 1, subtotal_cents, asignado_a,
  });
  // unassigned $100 line among two diners: $50 each
  expect(partes([l(1, 10000, [])], [1, 2])).toEqual({ 1: 5000, 2: 5000 });
  // 5 cents among three assignees: leftover goes to the first one only (3/1/1)
  expect(partes([l(1, 5, [1, 2, 3])], [1, 2, 3])).toEqual({ 1: 3, 2: 1, 3: 1 });
});

test("late_patch_response_does_not_overwrite_newer_state", async () => {
  let release: () => void = () => {};
  const gate = new Promise<void>((r) => (release = r));
  let estado = "ABIERTA";
  vi.stubGlobal("fetch", async (_url: string, init?: RequestInit) => {
    if (init?.method === "PATCH") {
      await gate;
      return Response.json({});
    }
    return Response.json(cargos(estado));
  });
  let fire: () => void = () => {};
  vi.stubGlobal("WebSocket", class {
    onopen: (() => void) | null = null;
    onmessage: ((e: { data: string }) => void) | null = null;
    onclose = null;
    constructor() { fire = () => this.onmessage?.({ data: JSON.stringify({ type: "x" }) }); }
    close() {}
  });
  render(<Tab {...ctx} />);
  const toggle = await screen.findByRole("switch", { name: "Es mío: Tacos al pastor" });
  fireEvent.click(toggle);
  estado = "COBRANDO";
  fire();
  release();
  await waitFor(() => expect(screen.getByRole("switch", { name: "Es mío: Tacos al pastor" })).toBeDisabled());
});
