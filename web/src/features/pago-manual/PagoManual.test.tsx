import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { PagoManual } from "./PagoManual";

let live: { tipo: string; estado: string } | null = null;
vi.mock("../../lib/realtime", () => ({ useRealtime: () => ({ last: live, connected: true }) }));

const MAPA = {
  negocio_id: 1,
  mesas: [
    {
      lugar_id: 4,
      nombre: "Mesa 4",
      sesion_id: 7,
      participantes: [
        { participante_id: 5, cobro_id: 21, nombre: "Ana", monto_cents: 10120, cobro_estado: "ENVIADO", pagado: false },
        { participante_id: 6, cobro_id: 22, nombre: "Luis", monto_cents: 10120, cobro_estado: "PAGADO", pagado: true },
      ],
    },
  ],
};

function mockFetch() {
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    const post = init?.method === "POST";
    return { ok: true, status: 200, statusText: "OK", json: async () => (post ? { estado: "PAGADO" } : MAPA) };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const posts = (f: ReturnType<typeof mockFetch>) => f.mock.calls.filter(([, init]) => init?.method === "POST");

beforeEach(() => {
  live = null;
});
afterEach(() => vi.unstubAllGlobals());

test("cash_mark_requires_confirmation", async () => {
  const f = mockFetch();
  render(<PagoManual sesionId="7" />);
  expect(await screen.findByText("Ana")).toBeInTheDocument();
  expect(screen.getAllByRole("button", { name: /Pagó en efectivo/ })).toHaveLength(1); // Luis already paid
  fireEvent.click(screen.getByRole("button", { name: /Pagó en efectivo/ }));
  expect(posts(f)).toHaveLength(0); // asking first, nothing recorded yet
  expect(screen.getByText(/¿Confirmas que Ana pagó \$101\.20 en efectivo\?/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Sí, ya pagó" }));
  await waitFor(() => expect(posts(f)).toHaveLength(1));
  expect(posts(f)[0][0]).toBe("/api/cobros/21/marcar-pagado");
  expect(JSON.parse(posts(f)[0][1]?.body as string)).toEqual({ metodo: "efectivo" });
});
