import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MenuCliente } from "./MenuCliente";

const menu = {
  secciones: [
    {
      id: 1,
      nombre: "Tacos",
      productos: [
        { id: 10, nombre: "Taco al pastor", descripcion: null, precio_base: 4500, precio_a_confirmar: false },
        { id: 11, nombre: "Pescado del día", descripcion: null, precio_base: 0, precio_a_confirmar: true },
      ],
    },
  ],
};

let carrito: Record<string, unknown>;
let calls: { url: string; method: string }[];

beforeEach(() => {
  calls = [];
  carrito = { negocio_id: 1, items: [], total_cents: 0, pedidos: [] };
  vi.stubGlobal("WebSocket", class { close() {} } as unknown as typeof WebSocket);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method });
      if (url.includes("/menu")) return new Response(JSON.stringify(menu));
      if (method === "PATCH") {
        const body = JSON.parse(String(init?.body));
        carrito = { ...carrito, items: [{ producto_id: body.producto_id, nombre: "Taco al pastor", cantidad: body.cantidad, subtotal_cents: 4500 * body.cantidad }], total_cents: 4500 * body.cantidad };
      }
      if (url.endsWith("/enviar")) {
        carrito = { ...carrito, items: [], total_cents: 0, pedidos: [{ id: 5, estado: "EN_PREPARACION", total_cents: 4500, motivo: null }] };
        return new Response(JSON.stringify({ id: 5 }), { status: 201 });
      }
      return new Response(JSON.stringify(carrito));
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

test("cart_total_comes_from_backend", async () => {
  render(<MenuCliente sesionId={1} participanteId={7} />);
  fireEvent.click(await screen.findByRole("button", { name: "Agregar Taco al pastor" }));
  await waitFor(() => expect(screen.getByTestId("total-carrito").textContent).toBe("$45.00"));
  const patch = calls.find((c) => c.method === "PATCH");
  expect(patch?.url).toBe("/api/sesiones/1/carrito");
});

test("enviar_pedido_requires_button", async () => {
  render(<MenuCliente sesionId={1} participanteId={7} />);
  fireEvent.click(await screen.findByRole("button", { name: "Agregar Taco al pastor" }));
  await waitFor(() => expect(screen.getByTestId("total-carrito").textContent).toBe("$45.00"));
  expect(calls.some((c) => c.url.endsWith("/enviar"))).toBe(false);
  fireEvent.click(screen.getByRole("button", { name: "Enviar pedido" }));
  await waitFor(() => expect(calls.some((c) => c.url.endsWith("/enviar") && c.method === "POST")).toBe(true));
});

test("status_updates_live", async () => {
  carrito = { negocio_id: 1, items: [], total_cents: 0, pedidos: [{ id: 5, estado: "EN_PREPARACION", total_cents: 4500, motivo: null }] };
  render(<MenuCliente sesionId={1} participanteId={7} />);
  expect(await screen.findByText("🍳 En preparación")).toBeInTheDocument();
});

test("rejected_order_shows_reason", async () => {
  carrito = { negocio_id: 1, items: [], total_cents: 0, pedidos: [{ id: 6, estado: "RECHAZADO", total_cents: 4500, motivo: "Se acabó" }] };
  render(<MenuCliente sesionId={1} participanteId={7} />);
  expect(await screen.findByText("Rechazado")).toBeInTheDocument();
  expect(screen.getByText("Motivo: Se acabó")).toBeInTheDocument();
});

test("precio_a_confirmar_cannot_be_ordered", async () => {
  render(<MenuCliente sesionId={1} participanteId={7} />);
  await screen.findByText("Pescado del día");
  expect(screen.queryByRole("button", { name: "Agregar Pescado del día" })).toBeNull();
  expect(screen.getByText("Pídelo al mesero")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Enviar pedido" })).toBeDisabled();
});
