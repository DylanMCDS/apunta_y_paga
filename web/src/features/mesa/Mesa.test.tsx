import { fireEvent, render, screen, waitFor } from "@testing-library/react";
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

test("shows the table header and asks consent before using the number", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(base)));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  expect(await screen.findByText("Estás en la Mesa 4 de El Fogón")).toBeInTheDocument();
  expect(screen.getByText(/aviso de privacidad/i)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Entrar a la mesa" })).toBeDisabled();
});

test("an unknown letrero shows a clear error", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ detail: "x" }, 404)));
  render(<MesaPage params={{ token: "viejo" }} />);

  expect(await screen.findByText(/letrero ya no es válido/i)).toBeInTheDocument();
});

test("joining with the simulated code shows the live bill and the demo badge", async () => {
  const replies = [
    json(base),
    json({
      ...base,
      participante_id: 7,
      cuenta: {
        lineas: [{ producto_id: 1, nombre: "Taco al pastor", cantidad: 4, precio_unitario_cents: 2800, subtotal_cents: 11200 }],
        subtotal_cents: 11200,
      },
    }),
  ];
  // URL-aware: the participantes slot GET is refused (403) and does not consume an ordered reply.
  const fetchMock = vi.fn(async (url: string) =>
    String(url).includes("/participantes") ? json({ detail: "x" }, 403) : (replies.shift() ?? json(base)),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  await screen.findByText("Estás en la Mesa 4 de El Fogón");
  fireEvent.change(screen.getByLabelText("Tu celular"), { target: { value: "5512345678" } });
  fireEvent.change(screen.getByLabelText("Código de verificación"), { target: { value: "123456" } });
  fireEvent.click(screen.getByLabelText(/acepto el aviso/i));
  fireEvent.click(screen.getByRole("button", { name: "Entrar a la mesa" }));

  expect(await screen.findByText("Taco al pastor")).toBeInTheDocument();
  expect(screen.getByText("$112.00", { selector: "[data-testid=total]" })).toBeInTheDocument();
  const urls = () => fetchMock.mock.calls.map((c) => String(c[0])).filter((u) => !u.includes("/participantes"));
  await waitFor(() => expect(urls()).toHaveLength(2));
  expect(urls()[1]).toBe("/api/auth/otp/verificar");
  expect(screen.getAllByText("Datos de demostración").length).toBeGreaterThan(0);
});

test("a joined table with no orders yet shows the empty state", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ...base, participante_id: 7, cuenta: { lineas: [], subtotal_cents: 0 } })));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  expect(await screen.findByText(/todavía no hay pedidos/i)).toBeInTheDocument();
});

test("a joined customer can split the bill, browse the menu and see how to pay", async () => {
  const joined = { ...base, participante_id: 7, cuenta: { lineas: [], subtotal_cents: 10001 } };
  const fetchMock = vi.fn(async (url: string) =>
    String(url) === "/api/sesiones/1/catalogo" ? json({ productos: [{ id: 1, nombre: "Agua de jamaica", precio_base: 3500 }] }) : json(joined),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Dividir" }));
  expect(screen.getByTestId("parte")).toHaveTextContent("$50.00");
  expect(screen.getByTestId("resto")).toHaveTextContent("Una persona paga $50.01");
  fireEvent.click(screen.getByLabelText("Más personas"));
  expect(screen.getByTestId("personas")).toHaveTextContent("3");

  fireEvent.click(screen.getByRole("tab", { name: "Menú" }));
  expect(await screen.findByText("Agua de jamaica")).toBeInTheDocument();

  fireEvent.click(screen.getByRole("tab", { name: "Pagar" }));
  expect(screen.getByText(/te llega el cobro por CoDi/i)).toBeInTheDocument();
});

test("Pagar shows the customer's own charge once the table is collecting", async () => {
  const cobro = { monto_cents: 5000, estado: "CREADO", metodo: "codi_push" };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ...base, estado: "COBRANDO", participante_id: 7, cuenta: { lineas: [], subtotal_cents: 10000 }, cobro })));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Pagar" }));
  expect(screen.getByTestId("cobro")).toHaveTextContent("$50.00");
  expect(screen.getByText(/apruébalo en tu app del banco/i)).toBeInTheDocument();
});

test.each(["codi_qr", "link", "efectivo"])("Pagar with a %s charge does not claim it was pushed to the phone", async (metodo) => {
  const cobro = { monto_cents: 5000, estado: "CREADO", metodo };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ...base, estado: "COBRANDO", participante_id: 7, cuenta: { lineas: [], subtotal_cents: 10000 }, cobro })));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Pagar" }));
  expect(screen.queryByText(/apruébalo en tu app del banco/i)).toBeNull();
  expect(screen.getByText(/pídele al mesero/i)).toBeInTheDocument();
});

test.each([
  ["codi_push", /apruébalo en tu app del banco/i],
  ["codi_qr", /pídele al mesero/i],
  ["link", /pídele al mesero/i],
  ["efectivo", /pídele al mesero/i],
])("Pagar with an ENVIADO %s charge shows the payment instruction, not the raw state", async (metodo, texto) => {
  const cobro = { monto_cents: 5000, estado: "ENVIADO", metodo };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json({ ...base, estado: "COBRANDO", participante_id: 7, cuenta: { lineas: [], subtotal_cents: 10000 }, cobro })));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);

  fireEvent.click(await screen.findByRole("tab", { name: "Pagar" }));
  expect(screen.getByText(texto)).toBeInTheDocument();
  expect(screen.queryByText(/Estado del cobro/i)).toBeNull();
});

test("the live bill subscribes to the server's /api/ws/sesion/<id> path", async () => {
  const urls: string[] = [];
  class FakeSocket {
    constructor(url: string) {
      urls.push(url);
    }
    close() {}
  }
  vi.stubGlobal("WebSocket", FakeSocket as unknown as typeof WebSocket);
  const joined = { ...base, participante_id: 7, cuenta: { lineas: [], subtotal_cents: 0 } };
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(json(joined)));
  render(<MesaPage params={{ token: "mesa-cuatro" }} />);
  await waitFor(() => expect(urls.length).toBeGreaterThan(0));
  expect(new URL(urls[0]).pathname).toBe("/api/ws/sesion/1");
});
