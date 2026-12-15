import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MesaPage } from "./MesaPage";

const base = { negocio: "El Fogón", lugar: "Mesa 4", sesion_id: 1, estado: "ABIERTA", participante_id: null, demo_data: true, cuenta: null };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status });
}

beforeEach(() => {
  vi.stubGlobal("WebSocket", class { close() {} } as unknown as typeof WebSocket);
});
afterEach(() => vi.unstubAllGlobals());

test("offers WhatsApp verification with the table code and a returning-customer entry", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(base)));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  const wa = await screen.findByRole("link", { name: "Verificar por WhatsApp" });
  expect(wa.getAttribute("href")).toContain("https://wa.me/?text=");
  expect(decodeURIComponent(wa.getAttribute("href") ?? "")).toContain("mesa-cuatro");
  expect(screen.getByLabelText(/Tu apodo/)).toBeInTheDocument();
});

test("a returning customer is greeted by nickname and can erase their data", async () => {
  const replies = [
    json(base),
    json({ ...base, participante_id: 7, nombre: "Ana" }),
    json({ borrado: true, mensaje: "Borramos tu número, tu apodo y tu historial." }),
  ];
  // URL-aware: the participantes slot GET is refused (403) and does not consume an ordered reply.
  const fetchMock = vi.fn(async (url: string, _init?: RequestInit) =>
    String(url).includes("/participantes") ? json({ detail: "x" }, 403) : (replies.shift() ?? json(base)),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("button", { name: "Ya me verifiqué aquí antes" }));
  expect(await screen.findByText(/Hola Ana, ya estás en la Mesa 4/)).toBeInTheDocument();

  fireEvent.click(screen.getByRole("button", { name: "Borrar mis datos" }));
  expect(await screen.findByText(/Borramos tu número/)).toBeInTheDocument();
  const own = fetchMock.mock.calls.filter((c) => !String(c[0]).includes("/participantes"));
  expect(own[2][1]).toMatchObject({ method: "DELETE" });
});
