import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Cobrar } from "./Cobrar";
import type { DetectionFrame } from "./detection";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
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

async function cameraWithMap(includeSecondTable = false) {
  vi.useFakeTimers();
  let running = true;
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => ({
      getTracks: () => [{ stop: () => { running = false; } }],
    }) },
  });
  vi.stubGlobal("fetch", async () => Response.json({
    mesas: [{
      lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
      estado: "cuenta", sesion_id: 7, total_cents: 10120,
      participantes: [{ nombre: "Ana", monto_cents: 10120, pagado: false, cobro_estado: null }],
    }, ...(includeSecondTable ? [{
      lugar_id: 2, nombre: "Mesa 2", plano_x: 70, plano_y: 50, marker_id: 2,
      estado: "cuenta", sesion_id: 5, total_cents: 8000,
      participantes: [{ nombre: "Luz", monto_cents: 8000, pagado: false, cobro_estado: null }],
    }] : [])],
  }));

  let receive: ((event: { data: DetectionFrame }) => void) | undefined;
  class CameraWorker {
    set onmessage(handler: typeof receive) { receive = handler; }
    postMessage() {}
    terminate() { receive = undefined; }
  }
  vi.stubGlobal("Worker", CameraWorker);
  await act(async () => { render(<Cobrar />); });
  function detectFrame(markers: DetectionFrame["markers"]) {
    act(() => receive?.({ data: { width: 200, height: 100, markers } }));
  }
  return {
    detect(id: number) {
      detectFrame([{ id, corners: [{ x: 20, y: 20 }, { x: 40, y: 40 }] }]);
    },
    detectFrame,
    isRunning: () => running,
  };
}

function markerAt(id: number, x: number): DetectionFrame["markers"][number] {
  return { id, corners: [
    { x: x - 10, y: 40 }, { x: x + 10, y: 40 },
    { x: x + 10, y: 60 }, { x: x - 10, y: 60 },
  ] };
}

test("nearest_to_reticle_is_selected", async () => {
  const camera = await cameraWithMap(true);
  camera.detectFrame([markerAt(4, 60), markerAt(2, 101)]);
  expect(screen.queryByText("Mesa 2 · detectada")).toBeVisible();
  expect(screen.getByText("Luz")).toBeVisible();
  expect(screen.queryByText("Ana")).not.toBeInTheDocument();
});

test("other_markers_are_tappable", async () => {
  const camera = await cameraWithMap(true);
  const markers = [markerAt(4, 101), markerAt(2, 60)];
  camera.detectFrame(markers);
  expect(screen.queryByText("Mesa 4 · detectada")).toBeVisible();
  const otherMarker = screen.queryByRole("button", { name: "Mesa 2" });
  expect(otherMarker).toBeVisible();
  if (otherMarker) fireEvent.click(otherMarker);
  camera.detectFrame(markers);
  expect(screen.queryByText("Mesa 2 · detectada")).toBeVisible();
  expect(screen.getByText("Luz")).toBeVisible();
});

test("foreign_marker_shows_warning_and_no_card", async () => {
  const camera = await cameraWithMap();
  camera.detect(4);
  expect(screen.getByRole("button", { name: /Cobrar a todos/ })).toBeEnabled();
  camera.detectFrame([markerAt(4, 60), markerAt(99, 101)]);
  expect(screen.queryByText("Letrero no reconocido: revísalo")).toBeVisible();
  expect(screen.queryByRole("button", { name: /Cobrar a todos/ })).not.toBeInTheDocument();
  expect(screen.queryByText("Ana")).not.toBeInTheDocument();
});

test("shows the detected table and its account while the camera stays open", async () => {
  const camera = await cameraWithMap();
  camera.detect(99);
  expect(screen.queryByText(/detectada/)).not.toBeInTheDocument();

  camera.detect(4);
  expect(screen.queryByText("Mesa 4 · detectada")).toBeVisible();
  expect(screen.getByText("Ana")).toBeVisible();
  act(() => vi.advanceTimersByTime(5_000));
  expect(screen.getByLabelText("Visor de la cámara")).toBeVisible();
  expect(camera.isRunning()).toBe(true);
});

test("opens the map after five seconds without a known marker", async () => {
  const camera = await cameraWithMap();
  act(() => vi.advanceTimersByTime(4_999));
  camera.detect(99);
  expect(screen.getByLabelText("Visor de la cámara")).toBeVisible();

  act(() => vi.advanceTimersByTime(1));
  expect(screen.queryByRole("button", { name: /Mesa 4/ })).toBeVisible();
  expect(camera.isRunning()).toBe(false);
});

test("cobrar_a_todos_posts_once", async () => {
  const requests: { url: string; method?: string; body?: BodyInit | null }[] = [];
  let finishCharge!: (response: Response) => void;
  const charge = new Promise<Response>((resolve) => { finishCharge = resolve; });
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url === "/api/negocio/mapa") {
      return Response.json({ mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 10120,
        participantes: [{ nombre: "Ana", monto_cents: 10120, pagado: false, cobro_estado: null }],
      }] });
    }
    requests.push({ url, method: init?.method, body: init?.body });
    return charge;
  });

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  const button = await screen.findByRole("button", { name: /Cobrar a todos/ });
  expect(button).toBeEnabled();
  act(() => {
    button.click();
    button.click();
  });
  expect(button).toBeDisabled();
  expect(requests).toEqual([{ url: "/api/sesiones/7/cobrar", method: "POST", body: undefined }]);
  await act(async () => finishCharge(Response.json({ cobros: [], fallidos: [] })));
  expect(screen.getByText("Cobros enviados.")).toBeVisible();
});

test("keeps the charge disabled for sample data", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByRole("button", { name: /Cobrar a todos/ })).toBeDisabled();
});

test("shows_split_amounts_before_first_cobro", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string) => url === "/api/negocio/mapa"
    ? Response.json({
      negocio_id: 1,
      mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 18400,
        participantes: [
          { nombre: "Ana", monto_cents: 0, pagado: false, cobro_estado: null },
          { nombre: "Luis", monto_cents: 0, pagado: false, cobro_estado: null },
        ],
      }],
    })
    : new Response(null, { status: 404 }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("Ana")).toBeVisible();
  expect(screen.getByText("Ana").closest("li")).toHaveTextContent("$101.20");
  expect(screen.getByText("Luis").closest("li")).toHaveTextContent("$101.20");
});

test("card_total_matches_sum_of_people", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string) => url === "/api/negocio/mapa"
    ? Response.json({
      mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 18400,
        participantes: [
          { nombre: "Ana", monto_cents: 0, pagado: false, cobro_estado: null },
          { nombre: "Luis", monto_cents: 0, pagado: false, cobro_estado: null },
        ],
      }],
    })
    : new Response(null, { status: 404 }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("$202.40")).toBeVisible();
  expect(screen.getByText("Subtotal $184.00 · Propina $18.40")).toBeVisible();
});

test("card_total_follows_server_amounts", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string) => url === "/api/negocio/mapa"
    ? Response.json({
      mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 18400,
        participantes: [
          { nombre: "Ana", monto_cents: 9200, pagado: false, cobro_estado: null },
          { nombre: "Luis", monto_cents: 9200, pagado: false, cobro_estado: null },
        ],
      }],
    })
    : new Response(null, { status: 404 }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("$184.00")).toBeVisible();
  expect(screen.getByText("Subtotal $184.00 · Propina $0.00")).toBeVisible();
});

test("card_line_shows_tip_as_amount_not_percent", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string) => url === "/api/negocio/mapa"
    ? Response.json({
      mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 18400,
        participantes: [
          { nombre: "Ana", monto_cents: 0, pagado: false, cobro_estado: null },
          { nombre: "Luis", monto_cents: 0, pagado: false, cobro_estado: null },
        ],
      }],
    })
    : new Response(null, { status: 404 }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("Subtotal $184.00 · Propina $18.40")).toBeVisible();
  expect(screen.queryByText(/Propina \d+%/)).not.toBeInTheDocument();
});

test("camera_view_uses_object_cover", async () => {
  const camera = await cameraWithMap();
  camera.detect(4);
  const video = screen.getByLabelText("Visor de la cámara");
  expect(video).toHaveClass("object-cover");
  expect(video).not.toHaveClass("object-contain");
  expect(document.querySelector("polygon")).toHaveAttribute("points", "20,20 40,40");
});

test("fallback_message_sits_in_a_surface_with_status_chip", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));
  render(<Cobrar />);
  expect(await screen.findByText("Sin cámara")).toBeVisible();
  expect(screen.getByText("Modo manual")).toBeVisible();
  expect(screen.getByRole("status")).toHaveTextContent("No se pudo abrir la cámara. Toca una mesa del mapa.");
});

test("shows_demo_badge_for_demo_map", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async () => Response.json({ demo_data: true, mesas: [] }));
  render(<Cobrar />);
  expect(await screen.findByText("Datos de demostración")).toBeVisible();
});

test("sample_map_says_it_is_sample", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));
  render(<Cobrar />);
  expect(await screen.findByText("Mapa de muestra: no pudimos cargar el del negocio.")).toBeVisible();
});

test("sample_map_card_shows_subtotal_and_tip", async () => {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async () => new Response(null, { status: 404 }));
  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  expect(await screen.findByText("Subtotal $184.00 · Propina $18.40")).toBeVisible();
  expect(screen.getByText("$202.40")).toBeVisible();
});

function mapWithTwo(requests: { url: string; method?: string; body?: BodyInit | null }[], reply: (url: string) => Response) {
  vi.stubGlobal("navigator", {
    mediaDevices: { getUserMedia: async () => { throw new DOMException("Permiso denegado", "NotAllowedError"); } },
  });
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url === "/api/negocio/mapa") {
      return Response.json({ mesas: [{
        lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, marker_id: 4,
        estado: "cuenta", sesion_id: 7, total_cents: 18400,
        participantes: [
          { participante_id: 11, nombre: "Ana", monto_cents: 0, pagado: false, cobro_estado: null },
          { participante_id: 12, nombre: "Luis", monto_cents: 0, pagado: false, cobro_estado: null },
        ],
      }] });
    }
    requests.push({ url, method: init?.method, body: init?.body });
    return reply(url);
  });
}

test("cobrar_a_uno_posts_single_participant", async () => {
  const requests: { url: string; method?: string; body?: BodyInit | null }[] = [];
  mapWithTwo(requests, () => Response.json({ cobros: [], fallidos: [] }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Cobrar a uno" }));
  await act(async () => fireEvent.click(screen.getByRole("button", { name: /Cobrar a Luis/ })));

  expect(requests).toEqual([
    { url: "/api/sesiones/7/cobrar", method: "POST", body: JSON.stringify({ participante_ids: [12] }) },
  ]);
  expect(await screen.findByText("Cobro enviado a Luis.")).toBeVisible();
  // only Luis was charged: the rest of the table can still be charged
  expect(screen.getByRole("button", { name: /Cobrar a todos/ })).toBeEnabled();
});

test("cambiar_division_reopens_split", async () => {
  const requests: { url: string; method?: string; body?: BodyInit | null }[] = [];
  mapWithTwo(requests, () => Response.json({ total: 18400, propina: 1840, partes: { "11": 14720, "12": 5520 } }));

  render(<Cobrar />);
  fireEvent.click(await screen.findByRole("button", { name: /Mesa 4/ }));
  fireEvent.click(await screen.findByRole("button", { name: "Cambiar división" }));
  for (const modo of ["Partes iguales", "Por consumo", "Yo pago todo", "Monto libre"]) {
    expect(screen.getByRole("button", { name: modo })).toBeVisible();
  }
  await act(async () => fireEvent.click(screen.getByRole("button", { name: "Por consumo" })));

  expect(screen.getByRole("button", { name: "Por consumo" })).toHaveAttribute("aria-pressed", "true");
  expect(requests).toEqual([{ url: "/api/sesiones/7/cuenta?modo=por_consumo", method: undefined, body: undefined }]);
  expect(await screen.findByText("$147.20")).toBeVisible();
  expect(screen.getByText("$55.20")).toBeVisible();
  // a preview never charges
  expect(requests.some((r) => r.url.endsWith("/cobrar"))).toBe(false);
});
