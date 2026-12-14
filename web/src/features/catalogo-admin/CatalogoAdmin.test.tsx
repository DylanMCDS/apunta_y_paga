import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { CatalogoAdmin } from "./CatalogoAdmin";

const PRODUCTOS = [
  {
    id: 1, nombre: "Taco al pastor", tipo: "comida", descripcion: null, precio_base: 2800, precio_a_confirmar: false,
    destacado_casa: false, etiquetas: [], alergenos: [], requiere_confirmacion: false, foto_url: null, vigente_hasta: null,
    variantes: [], modificadores: [], seccion_id: 10, activo: true, disponible: true, horario_desde: null, horario_hasta: null,
  },
  {
    id: 2, nombre: "Horchata grande", tipo: "bebida", descripcion: null, precio_base: 800, precio_a_confirmar: false,
    destacado_casa: true, etiquetas: [], alergenos: ["lacteos"], requiere_confirmacion: false, foto_url: null, vigente_hasta: null,
    variantes: [], modificadores: [], seccion_id: 11, activo: true, disponible: true, horario_desde: null, horario_hasta: null,
  },
];
const MENU = { negocio_id: 1, secciones: [{ id: 10, nombre: "Tacos", productos: [] }, { id: 11, nombre: "Bebidas", productos: [] }] };

type Call = [string, RequestInit | undefined];

function mockFetch() {
  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    const method = init?.method ?? "GET";
    let body: unknown = {};
    if (method === "GET" && url === "/api/negocio/mapa") body = { negocio_id: 1, mesas: [] };
    else if (method === "GET" && url === "/api/negocios/1/menu") body = MENU;
    else if (method === "GET" && url === "/api/negocios/1/productos") body = PRODUCTOS;
    else if (method === "POST" || method === "PATCH") body = { ...PRODUCTOS[0], ...JSON.parse((init?.body as string) ?? "{}") };
    return { ok: true, status: 200, statusText: "OK", json: async () => body };
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}
const writes = (f: ReturnType<typeof mockFetch>) => (f.mock.calls as Call[]).filter(([, init]) => init?.method && init.method !== "GET");

afterEach(() => vi.unstubAllGlobals());

test("se_acabo_toggle_posts_availability", async () => {
  const f = mockFetch();
  render(<CatalogoAdmin />);
  expect(await screen.findByText("Taco al pastor")).toBeInTheDocument();
  expect(screen.getByText("Tacos")).toBeInTheDocument(); // grouped by section
  fireEvent.click(screen.getByRole("button", { name: "Se acabó: Taco al pastor" }));
  await waitFor(() => expect(writes(f)).toHaveLength(1));
  expect(writes(f)[0][0]).toBe("/api/productos/1/disponibilidad");
  expect(JSON.parse(writes(f)[0][1]?.body as string)).toEqual({ disponible: false });
  expect(await screen.findByRole("button", { name: "Volver a ofrecer: Taco al pastor" })).toBeInTheDocument();
});

test("price_edit_shows_history", async () => {
  const f = mockFetch();
  render(<CatalogoAdmin />);
  fireEvent.click(await screen.findByRole("button", { name: "Editar precio: Taco al pastor" }));
  fireEvent.change(screen.getByLabelText("Precio de Taco al pastor"), { target: { value: "30" } });
  fireEvent.click(screen.getByRole("button", { name: "Guardar precio" }));
  await waitFor(() => expect(writes(f)).toHaveLength(1));
  expect(writes(f)[0][0]).toBe("/api/productos/1");
  expect(JSON.parse(writes(f)[0][1]?.body as string)).toEqual({ precio_base: 3000 });
  expect(await screen.findByText("$28.00 → $30.00")).toBeInTheDocument(); // the change just made stays visible as history
});

test("allergens_saved_only_as_declared", async () => {
  const f = mockFetch();
  render(<CatalogoAdmin />);
  fireEvent.click(await screen.findByRole("button", { name: "Alérgenos: Taco al pastor" }));
  expect(screen.getByText(/Declarados por el negocio, no verificados/)).toBeInTheDocument();
  fireEvent.click(screen.getByRole("checkbox", { name: "Gluten" }));
  fireEvent.click(screen.getByRole("button", { name: "Guardar alérgenos" }));
  await waitFor(() => expect(writes(f)).toHaveLength(1));
  expect(writes(f)[0][0]).toBe("/api/productos/1");
  // only the declared list is sent: never confirmed tags or anything inferred
  expect(JSON.parse(writes(f)[0][1]?.body as string)).toEqual({ alergenos_declarados: ["gluten"] });
});
