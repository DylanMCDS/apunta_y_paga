import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { Entrar } from "./Entrar";
import { redirectOnUnauthorized } from "./session";

const assign = vi.fn();

beforeEach(() => {
  Object.defineProperty(window, "location", {
    value: { assign, pathname: "/entrar", search: "" },
    writable: true,
  });
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  assign.mockReset();
});

function pressPin(pin: string) {
  for (const d of pin) fireEvent.click(screen.getByRole("button", { name: d }));
}

describe("Entrar", () => {
  it("login_redirects_to_mapa", async () => {
    const fetchMock = vi.fn(async (url: string, _init?: RequestInit) =>
      url.endsWith("/auth/personal/negocio")
        ? new Response(JSON.stringify({ nombre: "El Fogón" }), { status: 200 })
        : new Response(JSON.stringify({ nombre: "Dueña", rol: "dueño" }), { status: 200 }),
    );
    vi.stubGlobal("fetch", fetchMock);
    render(<Entrar />);
    expect(await screen.findByText("El Fogón")).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Teléfono"), { target: { value: "5500000001" } });
    pressPin("4821");
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));

    await waitFor(() => expect(assign).toHaveBeenCalledWith("/negocio"));
    const login = fetchMock.mock.calls.find(([u]) => String(u).endsWith("/auth/personal/login"));
    expect(JSON.parse((login![1] as RequestInit).body as string)).toEqual({ telefono: "5500000001", pin: "4821" });
  });

  it("shows an error and stays on a wrong PIN", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (url: string) =>
        url.endsWith("/auth/personal/negocio")
          ? new Response(JSON.stringify({ nombre: "El Fogón" }), { status: 200 })
          : new Response(JSON.stringify({ detail: "Teléfono o PIN incorrecto" }), { status: 401 }),
      ),
    );
    render(<Entrar />);
    fireEvent.change(screen.getByLabelText("Teléfono"), { target: { value: "5500000001" } });
    pressPin("0000");
    fireEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(assign).not.toHaveBeenCalled();
  });
});

describe("redirectOnUnauthorized", () => {
  it("unauthorized_response_redirects_to_entrar", async () => {
    const base = vi.fn(async () => new Response("{}", { status: 401 }));
    const wrapped = redirectOnUnauthorized(base as unknown as typeof fetch, () => "/negocio", assign);

    await wrapped("/api/negocio/mapa");
    expect(assign).toHaveBeenCalledWith("/entrar");
  });

  it("never redirects customers, the login call or /entrar itself", async () => {
    const base = vi.fn(async () => new Response("{}", { status: 401 }));
    await redirectOnUnauthorized(base as unknown as typeof fetch, () => "/l/abc", assign)("/api/mesa/x");
    await redirectOnUnauthorized(base as unknown as typeof fetch, () => "/negocio", assign)("/api/auth/personal/login");
    await redirectOnUnauthorized(base as unknown as typeof fetch, () => "/entrar", assign)("/api/negocio/mapa");
    expect(assign).not.toHaveBeenCalled();
  });
});
