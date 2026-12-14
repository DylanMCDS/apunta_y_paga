import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AlertasPanel } from "./AlertasPanel";
import { LlamarMesero, REINTENTO_MS } from "./LlamarMesero";
import { MesaAcciones } from "./MesaAcciones";

let live: unknown = null;
vi.mock("../../lib/realtime", () => ({ useRealtime: () => ({ last: live, connected: true }) }));

type Call = [string, RequestInit | undefined];

function mockFetch(routes: Record<string, unknown>) {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const key = `${init?.method ?? "GET"} ${url}`;
    const route = routes[key] ?? {};
    const body = typeof route === "function" ? route() : route;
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
  // The map is the source of truth: after the POST the session is gone from it and the table reads free.
  let liberada = false;
  const MESA4 = { lugar_id: 4, nombre: "Mesa 4", sesion_id: 7, total_cents: 30360 };
  const f = mockFetch({
    "GET /api/negocio/mapa": () => ({ mesas: [liberada ? { lugar_id: 4, nombre: "Mesa 4", sesion_id: null, total_cents: 0 } : MESA4] }),
    "POST /api/sesiones/7/liberar": () => {
      liberada = true;
      return { sesion_id: 7, estado: "CERRADA" };
    },
  });
  render(<MesaAcciones sesionId="7" />);
  expect(await screen.findByText("$303.60")).toBeInTheDocument();
  expect(screen.queryByText("Mesa libre")).not.toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "Liberar mesa" }));
  expect(await screen.findByText("Mesa libre")).toBeInTheDocument();
  expect(screen.queryByText("$303.60")).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Liberar mesa" })).toBeDisabled();
  expect(posts(f)[0][0]).toBe("/api/sesiones/7/liberar");
});

test("alert_shows_age_and_only_buzzes_for_my_tables", async () => {
  const vibrate = vi.fn();
  vi.stubGlobal("navigator", { ...navigator, vibrate });
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const hace12 = new Date(Date.now() - 12 * 60000).toISOString();
  mockFetch({ "GET /api/alertas": [] });
  render(<AlertasPanel mesa={null} />);
  await act(async () => vi.advanceTimersByTimeAsync(1600));
  mockFetch({ "GET /api/alertas": [{ ...ALERTA, id: 9, tipo: "pidio_cuenta_sin_pagar", creada_en: hace12, para_mi: false }] });
  await act(async () => vi.advanceTimersByTimeAsync(5000));
  vi.useRealTimers();
  expect(await screen.findByText("hace 12 min")).toBeInTheDocument(); // elapsed time of the overdue bill
  expect(vibrate).not.toHaveBeenCalled(); // another waiter's table: this phone stays quiet
});

test("move_refreshes_the_map_and_blocks_overlapping_actions", async () => {
  let movida = false;
  const f = mockFetch({
    "GET /api/negocio/mapa": () => ({
      mesas: movida
        ? [{ lugar_id: 2, nombre: "Mesa 2", sesion_id: 7, total_cents: 30360 }, { lugar_id: 4, nombre: "Mesa 4", sesion_id: null }]
        : [{ lugar_id: 4, nombre: "Mesa 4", sesion_id: 7, total_cents: 30360 }, { lugar_id: 2, nombre: "Mesa 2", sesion_id: null }],
    }),
    "POST /api/sesiones/7/mover": () => {
      movida = true;
      return { id: 7, lugar_id: 2, estado: "COBRANDO" };
    },
  });
  render(<MesaAcciones sesionId="7" />);
  expect(await screen.findByText("Acciones de Mesa 4")).toBeInTheDocument();
  fireEvent.change(screen.getByLabelText("Mover a una mesa libre"), { target: { value: "2" } });
  const mover = screen.getByRole("button", { name: "Mover" });
  fireEvent.click(mover);
  fireEvent.click(mover); // an overlapping tap must not post twice
  expect(await screen.findByText("Acciones de Mesa 2")).toBeInTheDocument(); // header follows the server
  expect(posts(f)).toHaveLength(1);
});

test("llamar_mesero_can_be_repeated_after_the_wait", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  const f = mockFetch({ "POST /api/sesiones/7/llamar": ALERTA });
  render(<LlamarMesero sesionId={7} participanteId={5} total_cents={0} cobro={null} />);
  fireEvent.click(screen.getByRole("button", { name: "Llamar mesero" }));
  await act(async () => vi.advanceTimersByTimeAsync(10));
  expect(screen.queryByRole("button", { name: "Llamar mesero" })).not.toBeInTheDocument();
  await act(async () => vi.advanceTimersByTimeAsync(REINTENTO_MS + 100));
  vi.useRealTimers();
  fireEvent.click(await screen.findByRole("button", { name: "Llamar mesero" }));
  await waitFor(() => expect(posts(f)).toHaveLength(2));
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
