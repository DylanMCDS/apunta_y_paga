import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import { route } from "./route";

const productos = [
  { id: 1, nombre: "Taco al pastor", tipo: "comida", precio_base: 2800 },
  { id: 2, nombre: "Taco de suadero", tipo: "comida", precio_base: 3000 },
  { id: 3, nombre: "Horchata grande", tipo: "bebida", precio_base: 800 },
  { id: 4, nombre: "Jarrito", tipo: "bebida", precio_base: 400 },
];

function abrirCatalogo(estado = 201) {
  const pedidos: { producto_id: number; cantidad: number }[][] = [];
  vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
    if (path === "/api/sesiones/7/catalogo") {
      return Response.json({ mesa: "Mesa 4", negocio: "El Fogón", demo_data: true, productos });
    }
    if (path === "/api/sesiones/7/cargos" && init?.method === "POST" && typeof init.body === "string") {
      if (estado !== 201) return Response.json({}, { status: estado });
      const { lineas } = JSON.parse(init.body);
      pedidos.push(lineas);
      return Response.json({ total_cents: 18400 }, { status: 201 });
    }
    return Response.json({}, { status: 404 });
  });
  render(<route.Component params={{ sesionId: "7" }} />);
  return pedidos;
}

function agregar(nombre: string, cantidad = 1) {
  const control = screen.getByRole("button", { name: `Agregar ${nombre}` });
  for (let i = 0; i < cantidad; i++) fireEvent.click(control);
}

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("catálogo del mesero", () => {
  it("suma el pedido de $184.00 y reinicia las cantidades al confirmar", async () => {
    const pedidos = abrirCatalogo();
    const encabezado = await screen.findByRole("heading", { name: "Pedido · Mesa 4" }).catch(() => null);
    expect(encabezado).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Confirmar pedido" })).toBeDisabled();
    agregar("Taco al pastor", 5);
    fireEvent.click(screen.getByRole("button", { name: "Quitar Taco al pastor" }));
    agregar("Taco de suadero", 2);
    agregar("Horchata grande");
    agregar("Jarrito");
    expect(screen.getByLabelText("Total del pedido")).toHaveTextContent("$184.00");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    expect(await screen.findByText("Pedido confirmado. Cuenta de la mesa: $184.00")).toBeInTheDocument();
    expect(pedidos).toEqual([[
      { producto_id: 1, cantidad: 4 },
      { producto_id: 2, cantidad: 2 },
      { producto_id: 3, cantidad: 1 },
      { producto_id: 4, cantidad: 1 },
    ]]);
    expect(screen.getByLabelText("Total del pedido")).toHaveTextContent("$0.00");
  });

  it("marca la cantidad seleccionada para que el pedido se vea crecer", async () => {
    abrirCatalogo();
    await screen.findByRole("heading", { name: "Pedido · Mesa 4" });
    const cantidad = screen.getByLabelText("Cantidad de Taco al pastor");
    expect(cantidad).toHaveAttribute("data-seleccionado", "false");
    agregar("Taco al pastor");
    expect(cantidad).toHaveAttribute("data-seleccionado", "true");
    fireEvent.click(screen.getByRole("button", { name: "Quitar Taco al pastor" }));
    expect(cantidad).toHaveAttribute("data-seleccionado", "false");
  });

  it("conserva el pedido cuando la sesión deja de admitir cargos", async () => {
    abrirCatalogo(409);
    const encabezado = await screen.findByRole("heading", { name: "Pedido · Mesa 4" }).catch(() => null);
    expect(encabezado).toBeInTheDocument();
    agregar("Taco al pastor");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("La mesa ya no admite pedidos.");
    expect(screen.getByLabelText("Total del pedido")).toHaveTextContent("$28.00");
    expect(screen.getByRole("button", { name: "Confirmar pedido" })).toBeDisabled();
  });
});

describe("reintentos del pedido", () => {
  it("reenvía la misma clave de idempotencia al reintentar tras un fallo de red", async () => {
    const claves: (string | null)[] = [];
    let intentos = 0;
    vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
      if (path === "/api/sesiones/7/catalogo") {
        return Response.json({ mesa: "Mesa 4", negocio: "El Fogón", demo_data: true, productos });
      }
      if (path === "/api/sesiones/7/cargos" && init?.method === "POST") {
        claves.push(new Headers(init.headers).get("Idempotency-Key"));
        intentos += 1;
        if (intentos === 1) throw new TypeError("Failed to fetch");
        return Response.json({ total_cents: 2800 }, { status: 201 });
      }
      return Response.json({}, { status: 404 });
    });
    render(<route.Component params={{ sesionId: "7" }} />);
    await screen.findByRole("heading", { name: "Pedido · Mesa 4" });
    agregar("Taco al pastor");

    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    expect(await screen.findByRole("alert")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    expect(await screen.findByText("Pedido confirmado. Cuenta de la mesa: $28.00")).toBeInTheDocument();

    expect(claves).toHaveLength(2);
    expect(claves[0]).toBeTruthy();
    expect(claves[1]).toBe(claves[0]);
  });

  it("usa una clave nueva para la siguiente ronda confirmada", async () => {
    const claves: (string | null)[] = [];
    vi.stubGlobal("fetch", async (path: string, init?: RequestInit) => {
      if (path === "/api/sesiones/7/catalogo") {
        return Response.json({ mesa: "Mesa 4", negocio: "El Fogón", demo_data: true, productos });
      }
      if (path === "/api/sesiones/7/cargos" && init?.method === "POST") {
        claves.push(new Headers(init.headers).get("Idempotency-Key"));
        return Response.json({ total_cents: 2800 }, { status: 201 });
      }
      return Response.json({}, { status: 404 });
    });
    render(<route.Component params={{ sesionId: "7" }} />);
    await screen.findByRole("heading", { name: "Pedido · Mesa 4" });

    agregar("Taco al pastor");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    await screen.findByText("Pedido confirmado. Cuenta de la mesa: $28.00");
    agregar("Taco al pastor");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    await vi.waitFor(() => expect(claves).toHaveLength(2));

    expect(claves[0]).toBeTruthy();
    expect(claves[1]).not.toBe(claves[0]);
  });
});

describe("sin conexión", () => {
  it("muestra el banner con el tamaño de la cola al confirmar offline", async () => {
    vi.spyOn(navigator, "onLine", "get").mockReturnValue(false);
    abrirCatalogo();
    await screen.findByRole("heading", { name: "Pedido · Mesa 4" });
    agregar("Taco al pastor");
    fireEvent.click(screen.getByRole("button", { name: "Confirmar pedido" }));
    expect(await screen.findByText(/Sin conexión · 1 pedido en cola/)).toBeInTheDocument();
    vi.restoreAllMocks();
  });
});
