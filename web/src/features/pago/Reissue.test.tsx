import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { route } from "./route";

const reissueUrl = "/api/sesiones/7/cobros/41/qr";
const qrPayload = "CODI-QR-PAYLOAD";

function openPayment() {
  const requests: string[] = [];
  let respond!: (response: Response) => void;
  const pending = new Promise<Response>((resolve) => { respond = resolve; });
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (url === "/api/sesiones/7/ticket?participante_id=41") return new Response(null, { status: 403 });
    if (url === "/api/sesiones/7/mi-cobro?participante_id=41") {
      return Response.json({
        participante_id: 41, estado: "ENVIADO", metodo: "codi_push",
        monto_cents: 10120, propina_cents: 0, negocio: "El Fogón",
        qr_url: null, link_url: null, demo_data: true,
      });
    }
    requests.push(`${init?.method ?? "GET"} ${url}`);
    return pending;
  });
  history.replaceState(null, "", "/pago/7?participante=41");
  render(<route.Component params={{ sesion: "7" }} />);
  return { respond, requests };
}

afterEach(() => {
  history.replaceState(null, "", "/");
  vi.unstubAllGlobals();
});

test("no_me_llego_posts_reissue_once", async () => {
  const { requests } = openPayment();
  await screen.findByText(/cobro de \$101\.20 de El Fogón/);
  const button = screen.getByRole("button", { name: "No me llegó" });
  fireEvent.click(button);
  expect(requests).toEqual([`POST ${reissueUrl}`]);
  expect(button).toBeDisabled();
  fireEvent.click(button);
  expect(requests).toEqual([`POST ${reissueUrl}`]);
});

test("renders_returned_qr_payload", async () => {
  const { respond } = openPayment();
  await screen.findByText(/cobro de \$101\.20 de El Fogón/);
  fireEvent.click(screen.getByRole("button", { name: "No me llegó" }));
  respond(Response.json({
    cobro: { participante_id: 41, estado: "ENVIADO", metodo: "codi_qr", monto: 10700 },
    qr_url: qrPayload,
    qr_modules: ["010", "111", "010"],
    demo_data: true,
  }));
  expect(await screen.findByRole("img", { name: "Código QR de CoDi" })).toHaveProperty("tagName", "svg");
  expect(screen.getByRole("img").querySelector("path")).toHaveAttribute("d", "M1 0h1v1h-1zM0 1h1v1h-1zM1 1h1v1h-1zM2 1h1v1h-1zM1 2h1v1h-1z");
  expect(screen.getByText("$107.00")).toBeInTheDocument();
  expect(screen.getByText("Notificación reemplazada")).toBeInTheDocument();
  expect(screen.getByText("Datos de demostración")).toBeInTheDocument();
  expect(screen.queryByText(/Revisa tu app del banco/)).not.toBeInTheDocument();
});

test.each([409, 503])("shows_error_when_reissue_refused (%i)", async (status) => {
  const { respond } = openPayment();
  await screen.findByText(/cobro de \$101\.20 de El Fogón/);
  fireEvent.click(screen.getByRole("button", { name: "No me llegó" }));
  respond(Response.json({ detail: "reissue refused" }, { status }));
  expect(await screen.findByRole("alert")).toHaveTextContent("Avisa al mesero");
  expect(screen.queryByRole("img", { name: "Código QR de CoDi" })).not.toBeInTheDocument();
});

test("labels_demo_payment_while_waiting_and_after_refusal", async () => {
  const { respond } = openPayment();
  await screen.findByText(/cobro de \$101\.20 de El Fogón/);
  expect(screen.getByText("Datos de demostración")).toBeInTheDocument();
  fireEvent.click(screen.getByRole("button", { name: "No me llegó" }));
  respond(Response.json({ detail: "reissue refused" }, { status: 409 }));
  expect(await screen.findByRole("alert")).toBeInTheDocument();
  expect(screen.getByText("Datos de demostración")).toBeInTheDocument();
});
