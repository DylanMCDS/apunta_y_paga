import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { route } from "./route";

const LLAVE = "pey_test_llave_secreta_1234";

type Llamada = { path: string; method: string; body: unknown };

function backend() {
  const llamadas: Llamada[] = [];
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : undefined;
    llamadas.push({ path, method, body });
    if (path === "/api/negocios" && method === "POST") return Response.json({ negocio_id: 7 }, { status: 201 });
    if (path === "/api/negocio/pey" && method === "PUT") {
      return Response.json({
        conectado: true,
        api_key_ultimos4: "1234",
        webhook_secret_ultimos4: "5678",
        webhook_url: "https://apunta.example/webhooks/pey/7",
      });
    }
    return Response.json({}, { status: 404 });
  });
  return llamadas;
}

function llenar(etiqueta: RegExp, valor: string) {
  fireEvent.change(screen.getByLabelText(etiqueta), { target: { value: valor } });
}

async function crearNegocio() {
  llenar(/nombre del negocio/i, "El Fogón");
  fireEvent.click(screen.getByRole("button", { name: /restaurante/i }));
  llenar(/tu nombre/i, "Lupe");
  llenar(/teléfono/i, "5555550100");
  llenar(/^pin/i, "1234");
  fireEvent.click(screen.getByRole("button", { name: /crear negocio/i }));
  await screen.findByRole("heading", { name: /conecta pey/i });
}

beforeEach(() => localStorage.clear());
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("alta wizard", () => {
  it("wizard_creates_business_with_giro", async () => {
    const llamadas = backend();
    render(<route.Component params={{}} />);
    expect(screen.getAllByRole("listitem").length).toBeGreaterThanOrEqual(8);
    await crearNegocio();
    const alta = llamadas.find((l) => l.path === "/api/negocios");
    expect(alta?.body).toMatchObject({ nombre: "El Fogón", giro: "restaurante", nombre_dueno: "Lupe" });
  });

  it("pey_key_is_masked_after_save", async () => {
    backend();
    render(<route.Component params={{}} />);
    await crearNegocio();
    const campo = screen.getByLabelText(/llave de pey/i) as HTMLInputElement;
    expect(campo.type).toBe("password");
    fireEvent.change(campo, { target: { value: LLAVE } });
    llenar(/secreto del webhook/i, "whsec_secreto_5678");
    fireEvent.click(screen.getByRole("button", { name: /guardar/i }));
    await screen.findByText(/webhooks\/pey\/7/);
    expect(screen.getByText(/1234/)).toBeTruthy();
    expect(document.body.textContent).not.toContain(LLAVE);
    expect(document.body.innerHTML).not.toContain(LLAVE);
  });

  it("wizard_resumes_at_last_step", async () => {
    backend();
    const primera = render(<route.Component params={{}} />);
    await crearNegocio();
    primera.unmount();
    render(<route.Component params={{}} />);
    expect(await screen.findByRole("heading", { name: /conecta pey/i })).toBeTruthy();
    await waitFor(() => expect(screen.queryByLabelText(/nombre del negocio/i)).toBeNull());
  });
});
