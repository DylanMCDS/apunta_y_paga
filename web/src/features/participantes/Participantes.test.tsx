import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { mesaAction } from "./mesaAction";
import { route } from "./route";

let sockets: FakeSocket[] = [];
let lista: Record<string, unknown> = {};
let listaStatus = 200;
class FakeSocket {
  onopen: (() => void) | null = null;
  onmessage: ((m: { data: string }) => void) | null = null;
  onclose: (() => void) | null = null;
  url: string;
  constructor(url: string) {
    this.url = url;
    sockets.push(this);
  }
  close() {}
}

const emit = (tipo: string, participante_id: number, nombre?: string) =>
  act(() => sockets[0].onmessage?.({ data: JSON.stringify({ tipo, detalle: { participante_id, nombre } }) }));

beforeEach(() => {
  sockets = [];
  vi.stubGlobal("WebSocket", FakeSocket as unknown as typeof WebSocket);
  lista = { participantes: [], participante_id: 7, es_anfitrion: true };
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) =>
      init?.method === "POST" || !String(url).endsWith("/participantes")
        ? new Response(JSON.stringify({ ok: true }))
        : listaStatus === 200
          ? new Response(JSON.stringify(lista))
          : new Response("{}", { status: listaStatus }),
    ),
  );
  listaStatus = 200;
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const ctx = { sesionId: 1, participanteId: 7, total_cents: 0, cobro: null };

test("host_sees_pending_joiner_live", async () => {
  const View = mesaAction.Component;
  render(<View {...ctx} />);
  expect(screen.queryByRole("button", { name: "Aceptar" })).toBeNull();

  emit("participante_pendiente", 9, "Luis");
  expect(await screen.findByText("Luis quiere unirse a tu mesa")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Aceptar" }));
  await vi.waitFor(() =>
    expect(vi.mocked(fetch).mock.calls.map((c) => String(c[0]))).toContain("/api/sesiones/1/participantes/9/aprobar"),
  );

  emit("participante_aprobado", 9);
  await vi.waitFor(() => expect(screen.queryByText("Luis quiere unirse a tu mesa")).toBeNull());
});

test("joiner_sees_waiting_state", async () => {
  const View = mesaAction.Component;
  render(<View {...ctx} />);
  emit("participante_pendiente", 7);
  expect(await screen.findByText("Esperando a que la mesa te acepte")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Aceptar" })).toBeNull();

  emit("participante_aprobado", 7);
  await vi.waitFor(() => expect(screen.queryByText("Esperando a que la mesa te acepte")).toBeNull());
});

test("staff_removes_participant", async () => {
  vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "Date"] });
  const View = route.Component;
  render(<View params={{ sesionId: "1" }} />);
  emit("participante_pendiente", 9, "Luis");

  // approval is locked for the first 60 s
  expect(screen.getByRole("button", { name: /Aprobar en/ })).toBeDisabled();
  act(() => {
    vi.advanceTimersByTime(61_000);
  });
  expect(screen.getByRole("button", { name: "Aprobar" })).toBeEnabled();

  // removing asks for confirmation first
  fireEvent.click(screen.getByRole("button", { name: "Remover" }));
  expect(screen.getByText("¿Remover a Luis de la mesa?")).toBeInTheDocument();
  expect(vi.mocked(fetch).mock.calls.some((c) => c[1]?.method === "POST")).toBe(false);
  await act(async () => {
    fireEvent.click(screen.getByRole("button", { name: "Sí, remover" }));
  });
  expect(vi.mocked(fetch).mock.calls.map((c) => String(c[0]))).toContain("/api/sesiones/1/participantes/9/remover");
});

test("joiner_sees_waiting_state_without_a_live_event", async () => {
  listaStatus = 403; // the server published pending before this joiner subscribed, and refuses a pending caller the list
  const View = mesaAction.Component;
  render(<View {...ctx} />);
  expect(await screen.findByText("Esperando a que la mesa te acepte")).toBeInTheDocument();
});

test("host_sees_pending_joiner_already_waiting_on_entry", async () => {
  lista = {
    participantes: [{ participante_id: 9, nombre: "Luis", estado: "pendiente", pendiente_desde: 1000 }],
    participante_id: 7,
    es_anfitrion: true,
  };
  const View = mesaAction.Component;
  render(<View {...ctx} />);
  expect(await screen.findByText("Luis quiere unirse a tu mesa")).toBeInTheDocument();
});

test("non_host_never_gets_decision_buttons", async () => {
  lista = {
    participantes: [{ participante_id: 9, nombre: "Luis", estado: "pendiente", pendiente_desde: 1000 }],
    participante_id: 7,
    es_anfitrion: false,
  };
  const View = mesaAction.Component;
  render(<View {...ctx} />);
  await vi.waitFor(() => expect(vi.mocked(fetch)).toHaveBeenCalled());
  emit("participante_pendiente", 10, "Ana");
  await act(async () => {});
  expect(screen.queryByRole("button", { name: "Aceptar" })).toBeNull();
});

test("staff_opening_late_sees_persisted_pending_time", async () => {
  const hace = Math.floor(Date.now() / 1000) - 120;
  lista = {
    participantes: [{ participante_id: 9, nombre: "Luis", estado: "pendiente", pendiente_desde: hace }],
    participante_id: null,
    es_anfitrion: false,
  };
  const View = route.Component;
  render(<View params={{ sesionId: "1" }} />);
  expect(await screen.findByText("Luis")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Aprobar" })).toBeEnabled();
});
