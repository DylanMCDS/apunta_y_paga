import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { route } from "./route";

const linkUrl = "/api/sesiones/7/cobros/41/link";
const hosted = "https://pay.example.com/l/abc123";

function openPayment(estado: string, metodo = "codi_push") {
  const requests: string[] = [];
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url === "/api/sesiones/7/ticket?participante_id=41") return new Response(null, { status: 403 });
    if (url === "/api/sesiones/7/mi-cobro?participante_id=41") {
      return Response.json({
        participante_id: 41, estado, metodo, monto_cents: 10120, propina_cents: 0,
        negocio: "El Fogón", qr_url: null, link_url: null, demo_data: true,
      });
    }
    requests.push(`${init?.method ?? "GET"} ${url}`);
    if (url === linkUrl) {
      return Response.json({
        cobro: { participante_id: 41, estado: "ENVIADO", metodo: "link", monto: 10120 },
        link_url: hosted, enviado_por_whatsapp: false, demo_data: true,
      });
    }
    return new Response(null, { status: 404 });
  });
  history.replaceState(null, "", "/pago/7?participante=41");
  render(<route.Component params={{ sesion: "7" }} />);
  return requests;
}

afterEach(() => {
  history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
});

test("expired_push_shows_link_button", async () => {
  const requests = openPayment("EXPIRADO");
  fireEvent.click(await screen.findByRole("button", { name: "Pagar con tarjeta / Apple Pay / Google Pay" }));
  expect(requests).toEqual([`POST ${linkUrl}`]);
  expect(await screen.findByRole("link", { name: "Abrir enlace de pago" })).toHaveAttribute("href", hosted);
});

test("customer_can_choose_card_link", async () => {
  const requests = openPayment("ENVIADO");
  await screen.findByText(/cobro de \$101\.20 de El Fogón/);
  expect(screen.queryByRole("button", { name: "Pagar con tarjeta / Apple Pay / Google Pay" })).toBeNull();
  fireEvent.click(screen.getByRole("button", { name: "Prefiero pagar con tarjeta" }));
  expect(requests).toEqual([`POST ${linkUrl}`]);
  expect(await screen.findByRole("link", { name: "Abrir enlace de pago" })).toHaveAttribute("href", hosted);
});

test("replaced_cobro_is_labeled", async () => {
  openPayment("CANCELADO");
  expect(await screen.findByText("Cobro reemplazado")).toBeInTheDocument();
  expect(screen.queryByRole("button", { name: "Prefiero pagar con tarjeta" })).toBeNull();
});
