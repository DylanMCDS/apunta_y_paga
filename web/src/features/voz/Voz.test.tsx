import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Voz } from "./Voz";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });

const borrador = {
  intencion: "pedir",
  transcripcion: "dos de suadero y un refresco",
  items: [
    { producto_id: 1, nombre: "Suadero", cantidad: 2, modificadores: [], precio_unitario_cents: 4500, subtotal_cents: 9000 },
  ],
  candidatos: [
    {
      texto: "refresko",
      opciones: [
        { producto_id: 2, nombre: "Refresco" },
        { producto_id: 3, nombre: "Refresco light" },
      ],
    },
  ],
  total_cents: 9000,
  agotado: [],
  participante: null,
  mesa: null,
};

class FakeRecorder {
  static instances: FakeRecorder[] = [];
  ondataavailable?: (e: { data: Blob }) => void;
  onstop?: () => void;
  constructor() {
    FakeRecorder.instances.push(this);
  }
  start() {}
  stop() {
    this.ondataavailable?.({ data: new Blob(["abc"], { type: "audio/webm" }) });
    this.onstop?.();
  }
}

beforeEach(() => {
  FakeRecorder.instances = [];
  vi.stubGlobal("MediaRecorder", FakeRecorder as unknown as typeof MediaRecorder);
  Object.defineProperty(navigator, "mediaDevices", {
    configurable: true,
    value: { getUserMedia: vi.fn(async () => ({ getTracks: () => [{ stop() {} }] })) },
  });
});
afterEach(() => vi.unstubAllGlobals());

async function dictar() {
  const boton = screen.getByRole("button", { name: /mantén para hablar/i });
  fireEvent.pointerDown(boton);
  await waitFor(() => expect(FakeRecorder.instances).toHaveLength(1));
  fireEvent.pointerUp(boton);
  fireEvent.pointerUp(boton);
}

test("hold_to_talk_posts_audio_once", async () => {
  const fetchMock = vi.fn(async () => json(borrador));
  vi.stubGlobal("fetch", fetchMock);
  render(<Voz sesionId={9} mesaNombre="Mesa 4" />);
  await dictar();
  expect(await screen.findByText(/Mesa 4 · borrador/)).toBeInTheDocument();
  const posts = fetchMock.mock.calls as unknown as [string, RequestInit][];
  expect(posts).toHaveLength(1);
  expect(posts[0][0]).toBe("/api/comandas/voz");
  expect(JSON.parse(String(posts[0][1].body))).toHaveProperty("audio_b64");
});

test("yellow_item_requires_choice_before_confirm", async () => {
  vi.stubGlobal("fetch", vi.fn(async () => json(borrador)));
  render(<Voz sesionId={9} mesaNombre="Mesa 4" />);
  await dictar();
  const confirmar = await screen.findByRole("button", { name: "Confirmar" });
  expect(confirmar).toBeDisabled();
  fireEvent.click(screen.getByRole("button", { name: "Refresco" }));
  expect(screen.getByRole("button", { name: "Confirmar" })).toBeEnabled();
});

test("confirm_creates_cargos", async () => {
  const fetchMock = vi.fn(async (url: string) =>
    url.includes("/cargos") ? json({ total_cents: 13500 }, 201) : json(borrador),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<Voz sesionId={9} mesaNombre="Mesa 4" />);
  await dictar();
  fireEvent.click(await screen.findByRole("button", { name: "Refresco" }));
  const confirmar = screen.getByRole("button", { name: "Confirmar" });
  fireEvent.click(confirmar);
  fireEvent.click(confirmar);
  await waitFor(() => expect(screen.getByText(/Cargos creados/)).toBeInTheDocument());
  const cargos = fetchMock.mock.calls.filter(([u]) => String(u).includes("/cargos")) as unknown as [string, RequestInit][];
  expect(cargos).toHaveLength(1);
  expect(cargos[0][0]).toBe("/api/sesiones/9/cargos");
  expect(JSON.parse(String(cargos[0][1].body))).toEqual({
    lineas: [
      { producto_id: 1, cantidad: 2 },
      { producto_id: 2, cantidad: 1 },
    ],
  });
});
