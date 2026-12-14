import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MiParte } from "./MiParte";

let live: { tipo: string; estado: string } | null = null;
vi.mock("../../lib/realtime", () => ({ useRealtime: () => ({ last: live, connected: true }) }));

const CTX = { sesionId: 1, participanteId: 5, total_cents: 20240, cobro: null };
const CUENTA = { total: 18400, propina: 1840, partes: { "5": 10120, "6": 10120 } };
const COBRO = { cobro: { id: 9, monto: 10120, estado: "ENVIADO", metodo: "codi_push" }, demo_data: true };

function mockFetch() {
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => {
    const post = init?.method === "POST";
    return { ok: true, status: 200, statusText: "OK", json: async () => (post ? COBRO : CUENTA) };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

const posts = (f: ReturnType<typeof mockFetch>) => f.mock.calls.filter(([, init]) => init?.method === "POST");

beforeEach(() => {
  live = null;
});
afterEach(() => vi.unstubAllGlobals());

test("pagar_mi_parte_posts_once", async () => {
  const f = mockFetch();
  render(<MiParte {...CTX} />);
  const boton = screen.getByRole("button", { name: /^Pagar mi parte/ });
  fireEvent.click(boton);
  fireEvent.click(boton); // a double tap must not charge twice
  expect(await screen.findByText(/Revisa tu app del banco: cobro de \$101\.20/)).toBeInTheDocument();
  expect(posts(f)).toHaveLength(1);
  expect(posts(f)[0][0]).toBe("/api/cobros/mi-parte");
  expect(JSON.parse(posts(f)[0][1]?.body as string)).toEqual({});
});

test("pay_for_other_lists_unpaid_people", async () => {
  const f = mockFetch();
  render(<MiParte {...CTX} />);
  fireEvent.click(await screen.findByRole("button", { name: "Pagar por otra persona" }));
  expect(screen.queryByRole("button", { name: /Persona 5/ })).not.toBeInTheDocument(); // not me
  fireEvent.click(await screen.findByRole("button", { name: /Persona 6 · \$101\.20/ }));
  await waitFor(() => expect(posts(f)).toHaveLength(1));
  expect(JSON.parse(posts(f)[0][1]?.body as string)).toEqual({ por_participante_id: 6 });
});
