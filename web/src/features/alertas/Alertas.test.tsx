import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AlertasPanel } from "./AlertasPanel";
import { LlamarMesero } from "./LlamarMesero";
import { MesaAcciones } from "./MesaAcciones";

let live: unknown = null;
vi.mock("../../lib/realtime", () => ({ useRealtime: () => ({ last: live, connected: true }) }));

type Call = [string, RequestInit | undefined];

function mockFetch(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url}`;
    const body = routes[key] ?? {};
    return { ok: true, status: 200, statusText: "OK", json: async () => body };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
const posts = (f: ReturnType<typeof mockFetch>) => (f.mock.calls as Call[]).filter(([, init]) => init?.method === "POST");

const ALERTA = { id: 3, sesion_id: 7, tipo: "llamar_mesero", creada_en: "2026-12-14T20:00:00Z", atendida_en: null };

beforeEach(() => {
  live = null;
});
afterEach(() => vi.unstubAllGlobals());

test("alert_appears_live_and_can_be_attended", async () => {
  const vibrate = vi.fn();
  vi.stubGlobal("navigator", { ...navigator, vibrate });
  vi.useFakeTimers({ shouldAdvanceTime: true });
  mockFetch({ "GET /api/alertas": [] });
  render(<AlertasPanel mesa={null} />);
  await act(async () => vi.advanceTimersByTimeAsync(1600)); // first read: nothing yet
  expect(screen.queryByText(/llama al mesero/)).not.toBeInTheDocument();
  expect(vibrate).not.toHaveBeenCalled();

  const f2 = mockFetch({ "GET /api/negocio/mapa": { mesas: [{ nombre: "Mesa 4", sesion_id: 7 }] }, "GET /api/alertas": [ALERTA],"POST /api/alertas/3/atender": { ...ALERTA, atendida_en: "x" } });
  await act(async () => vi.advanceTimersByTimeAsync(5000)); // next poll brings the call
  vi.useRealTimers();
  expect(await screen.findByText(/Mesa 4 llama al mesero/)).toBeInTheDocument();
  expect(vibrate).toHaveBeenCalled();
  fireEvent.click(screen.getByRole("button", { name: "Atender" }));
  await waitFor(() => expect(posts(f2)).toHaveLength(1));
  expect(posts(f2)[0][0]).toBe("/api/alertas/3/atender");
});

test("liberar_mesa_turns_table_gray", async () => {
  const f = mockFetch({ "POST /api/sesiones/7/liberar": { estado: "LIBERADA" } });
  render(<MesaAcciones sesionId="7" />);
  fireEvent.click(screen.getByRole("button", { name: "Liberar mesa" }));
  expect(await screen.findByText("Mesa libre")).toBeInTheDocument();
  expect(posts(f)[0][0]).toBe("/api/sesiones/7/liberar");
});

test("llamar_mesero_button_posts_alert", async () => {
  const f = mockFetch({ "POST /api/sesiones/7/llamar": ALERTA });
  render(<LlamarMesero sesionId={7} participanteId={5} total_cents={0} cobro={null} />);
  fireEvent.click(screen.getByRole("button", { name: "Llamar mesero" }));
  expect(await screen.findByText(/Avisamos al mesero/)).toBeInTheDocument();
  expect(posts(f)).toHaveLength(1);
  expect(posts(f)[0][0]).toBe("/api/sesiones/7/llamar");
});

test("dispute_resolution_requires_choice", async () => {
  const f = mockFetch({ "POST /api/sesiones/7/resolver": { sesion_id: 7, estado: "PAGADA" } });
  render(<MesaAcciones sesionId="7" />);
  const resolver = screen.getByRole("button", { name: "Resolver disputa" });
  expect(resolver).toBeDisabled(); // no resolution chosen yet
  fireEvent.click(screen.getByRole("radio", { name: "Condonar" }));
  expect(resolver).toBeEnabled();
  fireEvent.click(resolver);
  await waitFor(() => expect(posts(f)).toHaveLength(1));
  expect(posts(f)[0][0]).toBe("/api/sesiones/7/resolver");
  expect(JSON.parse(posts(f)[0][1]?.body as string)).toEqual({ resolucion: "condonar" });
});
