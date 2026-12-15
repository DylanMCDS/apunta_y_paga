import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Mostrador } from "./Mostrador";
import { MiTurno } from "./MiTurno";

const json = (body: unknown) => new Response(JSON.stringify(body));
const qr = { qr_token: "tok", codigo: "ab12cd34", expira_en_s: 20 };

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

test("queue_updates_live", async () => {
  let fila: unknown[] = [];
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => json(url.includes("/negocio/mostrador/qr") ? qr : { fila })),
  );
  render(<Mostrador negocioId={1} />);
  expect(await screen.findByText("Nadie en la fila")).toBeInTheDocument();
  expect(await screen.findByText("ab12cd34")).toBeInTheDocument();

  fila = [{ posicion: 1, sesion_id: 5, nombre: "Luis", listo: true, estado: "ABIERTA" }];
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cuenta.actualizada" }) }));
  expect(await screen.findByText("Luis")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Cobrar" })).toBeInTheDocument();
});

test("customer_sees_position", async () => {
  let fila = [
    { posicion: 1, sesion_id: 4, nombre: "Ana", listo: false, estado: "ABIERTA" },
    { posicion: 2, sesion_id: 5, nombre: "Luis", listo: false, estado: "ABIERTA" },
    { posicion: 3, sesion_id: 6, nombre: "Eva", listo: false, estado: "ABIERTA" },
  ];
  vi.stubGlobal("fetch", vi.fn(async () => json({ fila })));
  render(<MiTurno sesionId={6} negocioId={1} />);
  expect(await screen.findByText("Eres el #3")).toBeInTheDocument();

  fila = fila.slice(1).map((f, i) => ({ ...f, posicion: i + 1 }));
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo: "cuenta.actualizada" }) }));
  expect(await screen.findByText("Eres el #2")).toBeInTheDocument();
});

test("tapping_turn_opens_charge_card", async () => {
  const fila = [{ posicion: 1, sesion_id: 5, nombre: "Luis", listo: true, estado: "ABIERTA" }];
  const cobro = { id: 1, sesion_id: 5, participante_id: 2, monto: 9500, propina: 0, metodo: "CODI", estado: "ENVIADO" };
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") return json({ cobros: [cobro], fallidos: [] });
    return json(url.includes("/negocio/mostrador/qr") ? qr : { fila });
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Mostrador negocioId={1} />);

  const boton = await screen.findByRole("button", { name: "Cobrar" });
  fireEvent.click(boton);
  fireEvent.click(boton);
  expect(await screen.findByText("Enviado al banco")).toBeInTheDocument();
  await waitFor(() => expect(screen.getAllByText("Luis").length).toBeGreaterThan(0));
  const posts = fetchMock.mock.calls.filter(([, init]) => init?.method === "POST");
  expect(posts).toHaveLength(1);
  expect(posts[0][0]).toBe("/api/negocio/fila/5/cobrar");
});
