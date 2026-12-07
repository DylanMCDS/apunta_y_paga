import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Cobrar } from "./Cobrar";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("shows_tap_fallback_when_camera_denied", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: {
      getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); },
    },
  });
  vi.stubGlobal("fetch", async (url: string) => url === "/api/negocio/mapa"
    ? Response.json({
      negocio_id: 1,
      mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 20240,
        participantes: [
          { nombre: "Ana", monto_cents: 10120, pagado: false, cobro_estado: null },
          { nombre: "Luis", monto_cents: 10120, pagado: false, cobro_estado: null },
        ],
      }],
    })
    : new Response(null, { status: 404 }));

  render(<Cobrar />);
  expect(await screen.findByText("No se pudo abrir la cámara. Toca una mesa del mapa.")).toBeVisible();
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("Ana")).toBeVisible();
  expect(screen.getByText("Luis")).toBeVisible();
});
