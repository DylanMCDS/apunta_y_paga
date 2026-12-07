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
