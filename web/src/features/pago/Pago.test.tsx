import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { Pago } from "./Pago";

let live: { tipo: string; estado: string } | null = null;
vi.mock("../../lib/realtime", () => ({ useRealtime: () => ({ last: live, connected: true }) }));

const TICKET = {
  sesion_id: 1,
  negocio: "El Fogón",
  lugar: "Mesa 4",
  estado: "PAGADA",
  lineas: [
    { producto_id: 1, nombre: "Taco al pastor", cantidad: 4, precio_unitario_cents: 2800, subtotal_cents: 11200 },
    { producto_id: 2, nombre: "Jarrito", cantidad: 1, precio_unitario_cents: 400, subtotal_cents: 400 },
  ],
  subtotal_cents: 11600,
  propina_cents: 1160,
  total_cents: 12760,
  referencias: ["ref-abc"],
};

function mockFetch(status: number, body: unknown) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => ({ ok: status < 400, status, statusText: "x", json: async () => body })),
  );
}

beforeEach(() => {
  live = null;
});
afterEach(() => vi.unstubAllGlobals());

test("ticket_lists_frozen_items_tip_and_reference", async () => {
  mockFetch(200, TICKET);
  render(<Pago sesionId="1" />);
  expect(await screen.findByText("Taco al pastor")).toBeInTheDocument();
  expect(screen.getByText("$116.00")).toBeInTheDocument();
  expect(screen.getByText("$11.60")).toBeInTheDocument();
  expect(screen.getAllByText("$127.60")).toHaveLength(2); // hero stat + summary
  expect(screen.getByText("REFA BC")).toBeInTheDocument(); // folio, not the raw id (design critic P1)
  expect(screen.getByText(/Pagado · CoDi/)).toBeInTheDocument();
});

test("waits_with_the_bank_app_hero_before_pagado", async () => {
  mockFetch(403, { detail: "x" });
  render(<Pago sesionId="1" monto={10120} negocio="El Fogón" />);
  expect(await screen.findByText(/Revisa tu app del banco: cobro de \$101\.20 de El Fogón/)).toBeInTheDocument();
  expect(screen.getByText("Esperando confirmación")).toBeInTheDocument();
});

test("shows_qr_link_fallback_for_qr_method", async () => {
  mockFetch(403, { detail: "x" });
  render(<Pago sesionId="1" monto={10120} negocio="El Fogón" metodo="codi_qr" qrUrl="/qr/1.png" linkUrl="https://pago.test/c/1" />);
  expect(await screen.findByAltText("Código QR de CoDi")).toHaveAttribute("src", "/qr/1.png");
  expect(screen.getByRole("link", { name: /Abrir enlace de pago/ })).toHaveAttribute("href", "https://pago.test/c/1");
});

test("push_method_hides_fallback_until_not_received", async () => {
  mockFetch(403, { detail: "x" });
  render(<Pago sesionId="1" monto={10120} negocio="El Fogón" metodo="codi_push" linkUrl="https://pago.test/c/1" />);
  await screen.findByText(/Revisa tu app del banco/);
  expect(screen.queryByRole("link", { name: /Abrir enlace de pago/ })).toBeNull();
  screen.getByRole("button", { name: /No me llegó/ }).click();
  expect(await screen.findByRole("link", { name: /Abrir enlace de pago/ })).toBeInTheDocument();
});

test("turns_into_the_ticket_on_a_live_event", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValueOnce({ ok: false, status: 403, statusText: "x", json: async () => ({}) })
    .mockResolvedValue({ ok: true, status: 200, statusText: "OK", json: async () => TICKET });
  vi.stubGlobal("fetch", fetchMock);
  const { rerender } = render(<Pago sesionId="1" monto={10120} negocio="El Fogón" />);
  await screen.findByText(/Revisa tu app del banco/);
  live = { tipo: "mesa.actualizada", estado: "PAGADA" };
  rerender(<Pago sesionId="1" monto={10120} negocio="El Fogón" />);
  await waitFor(() => expect(screen.getByText("Taco al pastor")).toBeInTheDocument());
});

test("shows_error_state_on_server_failure", async () => {
  mockFetch(500, {});
  render(<Pago sesionId="1" />);
  expect(await screen.findByText(/No pudimos cargar tu ticket/)).toBeInTheDocument();
});

test("shows_loading_state_first", async () => {
  mockFetch(200, TICKET);
  render(<Pago sesionId="1" />);
  expect(screen.getByText(/Cargando/)).toBeInTheDocument();
  expect(await screen.findByText("Taco al pastor")).toBeInTheDocument();
});

test("sample_state_needs_no_server_and_is_labelled", () => {
  const fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
  render(<Pago sesionId="1" demo />);
  expect(screen.getByText("Taco al pastor")).toBeInTheDocument();
  expect(screen.getByText("Datos de demostración")).toBeInTheDocument();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("empty_ticket_says_so", async () => {
  mockFetch(200, { ...TICKET, lineas: [], subtotal_cents: 0, propina_cents: 0, total_cents: 0, referencias: [] });
  render(<Pago sesionId="1" />);
  expect(await screen.findByText(/no tiene consumos/)).toBeInTheDocument();
});

test("sample_ticket_shows_demo_badge_and_formatted_codi_folio", () => {
  render(<Pago sesionId="1" demo />);
  expect(screen.getByText("Datos de demostración")).toBeInTheDocument();
  expect(screen.getByText("DEMO 0001")).toBeInTheDocument();
  expect(screen.queryByText("DEMO-0001")).not.toBeInTheDocument();
});

test("copy_link_button_copies_the_payment_link", async () => {
  const writeText = vi.fn(async () => undefined);
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  mockFetch(403, { detail: "x" });
  render(<Pago sesionId="1" monto={10120} negocio="El Fogón" metodo="link" linkUrl="https://pago.test/c/1" />);
  (await screen.findByRole("button", { name: "Copiar enlace" })).click();
  expect(writeText).toHaveBeenCalledWith("https://pago.test/c/1");
  expect(await screen.findByText("Enlace copiado")).toBeInTheDocument();
});

test("ticket_hero_is_the_paid_share_with_table_total_secondary", async () => {
  mockFetch(200, TICKET);
  render(<Pago sesionId="1" monto={10120} negocio="El Fogón" />);
  expect(await screen.findByText("Total de la mesa")).toBeInTheDocument();
  expect(screen.getByText("$101.20")).toBeInTheDocument(); // what this customer paid, as on the waiting hero
  expect(screen.getByText("$127.60", { selector: "span.tnum" })).toBeInTheDocument(); // table total, secondary
});

test("labels_sample_qr_as_demo", async () => {
  mockFetch(403, { detail: "x" });
  render(
    <Pago sesionId="1" monto={10120} negocio="El Fogón" metodo="codi_qr" qrUrl="/qr/1.png" linkUrl="https://pago.test/c/1" qrDemo />,
  );
  expect(await screen.findByText("Código de muestra")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Copiar enlace" })).toBeInTheDocument();
});

function mockRoutes(routes: Record<string, { status: number; body: unknown }>) {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      const hit = Object.entries(routes).find(([path]) => url.includes(path));
      const r = hit ? hit[1] : { status: 404, body: {} };
      return { ok: r.status < 400, status: r.status, statusText: "x", json: async () => r.body };
    }),
  );
}

test("waiting_hero_reads_amount_from_server", async () => {
  mockRoutes({
    "/ticket": { status: 403, body: { detail: "x" } },
    "/mi-cobro": {
      status: 200,
      body: {
        participante_id: 41, estado: "ENVIADO", metodo: "codi_qr",
        monto_cents: 10120, propina_cents: 0, negocio: "El Fogón",
      },
    },
  });
  render(<Pago sesionId="1" participanteId="41" />);
  expect(await screen.findByText(/Revisa tu app del banco: cobro de \$101\.20 de El Fogón/)).toBeInTheDocument();
});

test("ticket_hero_uses_server_paid_share", async () => {
  mockFetch(200, { ...TICKET, mi_parte: { participante_id: 41, monto_cents: 10120, propina_cents: 0 } });
  render(<Pago sesionId="1" participanteId="41" />);
  expect(await screen.findByText("Total de la mesa")).toBeInTheDocument();
  expect(screen.getByText("$101.20")).toBeInTheDocument();
});

test("no_me_llego_with_push_only_offers_an_actionable_fallback", async () => {
  mockRoutes({
    "/ticket": { status: 403, body: { detail: "x" } },
    "/mi-cobro": {
      status: 200,
      body: {
        participante_id: 21, estado: "ENVIADO", metodo: "codi_push",
        monto_cents: 20000, propina_cents: 0, negocio: "El Fogón", qr_url: null, link_url: null,
      },
    },
  });
  render(<Pago sesionId="1" participanteId="21" />);
  (await screen.findByRole("button", { name: "No me llegó" })).click();
  expect(await screen.findByText(/Pídele al mesero que te reenvíe el cobro/)).toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
});

test("qr_method_uses_server_payload_from_mi_cobro", async () => {
  mockRoutes({
    "/ticket": { status: 403, body: { detail: "x" } },
    "/mi-cobro": {
      status: 200,
      body: {
        participante_id: 21, estado: "ENVIADO", metodo: "link",
        monto_cents: 10120, propina_cents: 0, negocio: "El Fogón",
        qr_url: null, link_url: "https://pago.test/c/real",
      },
    },
  });
  render(<Pago sesionId="2" participanteId="21" />);
  const a = await screen.findByRole("link", { name: "Abrir enlace de pago" });
  expect(a).toHaveAttribute("href", "https://pago.test/c/real");
});

test("qr_method_without_payload_does_not_claim_the_push_failed", async () => {
  mockRoutes({
    "/ticket": { status: 403, body: { detail: "x" } },
    "/mi-cobro": {
      status: 200,
      body: {
        participante_id: 21, estado: "ENVIADO", metodo: "codi_qr",
        monto_cents: 10120, propina_cents: 0, negocio: "El Fogón", qr_url: null, link_url: null,
      },
    },
  });
  render(<Pago sesionId="2" participanteId="21" />);
  expect(await screen.findByText(/Pídele al mesero que te muestre el código/)).toBeInTheDocument();
  expect(screen.queryByText(/no recibió la notificación/)).not.toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Reintentar" })).toBeInTheDocument();
});
