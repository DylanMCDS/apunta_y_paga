import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Pedidos } from "./Pedidos";

const pedido = { id: 7, sesion_id: 9, participante_id: 2, estado: "PENDIENTE", nota: null, total_cents: 18900, mesa: "Mesa 4", cliente: "Ana" };
const json = (body: unknown) => new Response(JSON.stringify(body));

let sockets: { onmessage?: (m: { data: string }) => void }[] = [];
class FakeSocket {
  onmessage?: (m: { data: string }) => void;
  constructor() {
    sockets.push(this);
  }
  close() {}
}

beforeEach(() => {
  sockets = [];
  vi.stubGlobal("WebSocket", FakeSocket as unknown as typeof WebSocket);
});
afterEach(() => vi.unstubAllGlobals());

test("pending_order_appears_live", async () => {
  let lista: unknown[] = [];
  vi.stubGlobal("fetch", vi.fn(async () => json(lista)));
  render(<Pedidos negocioId={1} />);
  expect(await screen.findByText("Sin pedidos pendientes")).toBeInTheDocument();

  lista = [pedido];
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cuenta.actualizada" }) }));
  expect(await screen.findByText(/Mesa 4/)).toBeInTheDocument();
  expect(screen.getByText("$189.00")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Aceptar" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Modificar" })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Rechazar" })).toBeInTheDocument();
});

test("accept_posts_once", async () => {
  let lista: unknown[] = [pedido];
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      lista = [];
      return json({ ...pedido, estado: "ACEPTADO" });
    }
    return json(lista);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Pedidos negocioId={1} />);

  const boton = await screen.findByRole("button", { name: "Aceptar" });
  fireEvent.click(boton);
  fireEvent.click(boton);
  await waitFor(() => expect(screen.queryByRole("button", { name: "Aceptar" })).not.toBeInTheDocument());
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(1);
  expect(posts[0][0]).toBe("/api/pedidos/7/aceptar");
});

test("duplicate_prompt_shown", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => json([{ ...pedido, posible_duplicado: true, duplicado_de: "Ana" }])));
  render(<Pedidos negocioId={1} />);
  expect(await screen.findByText("¿Es el mismo que pidió Ana por chat?")).toBeInTheDocument();
});
