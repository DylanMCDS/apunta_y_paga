import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Plano } from "./Plano";
import { avanzar, contarPaso } from "./walk";

class PE extends MouseEvent {}

const mesas = [
  { lugar_id: 1, nombre: "Mesa 1", plano_x: 20, plano_y: 20, marker_id: 1, estado: "libre" },
  { lugar_id: 2, nombre: "Mesa 2", plano_x: 60, plano_y: 40, marker_id: 2, estado: "libre" },
];
const personal = [{ id: 7, nombre: "Ana", telefono: "", rol: "mesero" }];

let calls: { path: string; method: string; body: unknown }[] = [];

beforeEach(() => {
  calls = [];
  vi.stubGlobal("PointerEvent", PE);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const path = String(url).replace(/^\/api/, "");
      const method = init?.method ?? "GET";
      calls.push({ path, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      if (path === "/negocio/mapa") return new Response(JSON.stringify({ negocio_id: 1, mesas }));
      if (path === "/negocio/personal") return new Response(JSON.stringify(personal));
      return new Response(JSON.stringify({ ok: true }));
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

async function listo() {
  render(<Plano />);
  const grid = await screen.findByRole("application", { name: /Plano del local/ });
  grid.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 200, right: 200, bottom: 200, x: 0, y: 0, toJSON() {} });
  return grid;
}

test("dragging_a_table_saves_position", async () => {
  const grid = await listo();
  const mesa = await screen.findByRole("button", { name: /Mesa 1/ });
  fireEvent.pointerDown(mesa, { clientX: 40, clientY: 40, pointerId: 1 });
  fireEvent.pointerMove(grid, { clientX: 100, clientY: 60, pointerId: 1 });
  fireEvent.pointerUp(grid, { clientX: 100, clientY: 60, pointerId: 1 });
  await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
  const patch = calls.find((c) => c.method === "PATCH")!;
  expect(patch.path).toBe("/negocio/lugares/1");
  expect(patch.body).toEqual({ x: 50, y: 30 });
});

test("a table moves with the arrow keys and saves", async () => {
  await listo();
  const mesa = await screen.findByRole("button", { name: /Mesa 2/ });
  fireEvent.keyDown(mesa, { key: "ArrowRight" });
  await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
  expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ x: 61, y: 40 });
});

test("cashier_pin_is_saved", async () => {
  const grid = await listo();
  fireEvent.click(await screen.findByRole("button", { name: /Marcar la caja/ }));
  fireEvent.click(grid, { clientX: 100, clientY: 160 });
  await waitFor(() => expect(calls.some((c) => c.method === "PUT" && c.path === "/negocio/plano")).toBe(true));
  expect(calls.find((c) => c.path === "/negocio/plano")!.body).toEqual({ caja: { x: 50, y: 80 }, rotacion: 0, ancho: 100, alto: 100 });
});

test("staff assignment sends the checked people", async () => {
  await listo();
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 1/ }));
  fireEvent.click(await screen.findByRole("checkbox", { name: "Ana" }));
  fireEvent.click(screen.getByRole("button", { name: "Guardar personal" }));
  await waitFor(() => expect(calls.some((c) => c.path === "/negocio/lugares/1/personal")).toBe(true));
  expect(calls.find((c) => c.path === "/negocio/lugares/1/personal")!.body).toEqual({ personal_ids: [7] });
});

test("walk_mode_proposes_positions", async () => {
  // pure maths: 10 steps heading east from the centre
  expect(avanzar({ x: 50, y: 50 }, 10, 90)).toEqual({ x: 85, y: 50 });
  expect(avanzar({ x: 50, y: 50 }, 10, 0)).toEqual({ x: 50, y: 15 });
  const a = contarPaso({ cuenta: 0, ultimoMs: 0 }, 13, 1000);
  expect(a.cuenta).toBe(1);
  expect(contarPaso(a, 13, 1100).cuenta).toBe(1); // too soon: same step

  await listo();
  fireEvent.click(await screen.findByRole("button", { name: "Caminar el local" }));
  fireEvent.change(screen.getByLabelText("Rumbo (grados)"), { target: { value: "90" } });
  for (let i = 0; i < 10; i++) fireEvent.click(screen.getByRole("button", { name: "Dar un paso" }));
  fireEvent.click(screen.getByRole("button", { name: /Marcar Mesa 1 aquí/ }));
  expect(screen.getByText(/Mesa 1 → 85, 50/)).toBeInTheDocument();
  // nothing is saved until the owner confirms
  expect(calls.some((c) => c.method === "PATCH")).toBe(false);
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Confirmar posiciones" }));
  });
  await waitFor(() => expect(calls.some((c) => c.method === "PATCH")).toBe(true));
  expect(calls.find((c) => c.method === "PATCH")!.body).toEqual({ x: 85, y: 50 });
});
