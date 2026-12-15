import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Cocina } from "./Cocina";

const items = [
  { id: 1, nombre: "Taco de suadero", cantidad: 2, nota: "sin cebolla" },
  { id: 2, nombre: "Agua de jamaica", cantidad: 1 },
];
const aceptado = { id: 7, sesion_id: 9, participante_id: 2, estado: "ACEPTADO", nota: null, total_cents: 18900, mesa: "Mesa 4", items };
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

test("accepted_order_appears_in_kitchen", async () => {
  let lista: unknown[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => json(url.includes("estado=ACEPTADO") ? lista : [])),
  );
  render(<Cocina negocioId={1} />);
  expect(await screen.findByText("Sin comandas en cocina")).toBeInTheDocument();

  lista = [aceptado];
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cuenta.actualizada" }) }));
  expect(await screen.findByText(/Mesa 4/)).toBeInTheDocument();
  expect(screen.getByText(/Taco de suadero/)).toBeInTheDocument();
  expect(screen.getByText("sin cebolla")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "En preparación" })).toBeInTheDocument();
});

test("listo_marks_entregado", async () => {
  let estado = "EN_PREPARACION";
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") {
      estado = "ENTREGADO";
      return json({ ...aceptado, estado });
    }
    return json(url.includes(`estado=${estado}`) ? [{ ...aceptado, estado }] : []);
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Cocina negocioId={1} />);

  const boton = await screen.findByRole("button", { name: "Listo" });
  fireEvent.click(boton);
  fireEvent.click(boton);
  await waitFor(() => expect(screen.queryByRole("button", { name: "Listo" })).not.toBeInTheDocument());
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(1);
  expect(posts[0][0]).toBe("/api/pedidos/7/entregar");
});
