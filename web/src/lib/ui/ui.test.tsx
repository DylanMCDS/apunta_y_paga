import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import { resolve } from "../../App";
import { matchPath } from "./router";
import { pesos } from "./money";
import { canUseStage, estadoDeSesion, VenueMap } from "./VenueMap";
import { AppShell } from "./shell";

test("matchPath reads params and rejects other paths", () => {
  expect(matchPath("/l/:token", "/l/abc123")).toEqual({ token: "abc123" });
  expect(matchPath("/negocio", "/cobrar")).toBeNull();
  expect(matchPath("/l/:token", "/l")).toBeNull();
});

test("the core paths resolve to their screens before features land", () => {
  expect(resolve("/negocio").route.shell).toBe("owner");
  expect(resolve("/l/xyz").params).toEqual({ token: "xyz" });
  expect(resolve("/l/xyz").route.shell).toBe("guest");
  expect(resolve("/nada").route.path).toBe("/");
});

test("money shows pesos with two decimals", () => {
  expect(pesos(18400)).toBe("$184.00");
  expect(pesos(10120)).toBe("$101.20");
});

test("session states map to table states", () => {
  expect(estadoDeSesion(null)).toBe("libre");
  expect(estadoDeSesion("ABIERTA")).toBe("comiendo");
  expect(estadoDeSesion("CUENTA_PEDIDA")).toBe("cuenta");
  expect(estadoDeSesion("PARCIAL")).toBe("cobrando");
  expect(estadoDeSesion("PAGADA")).toBe("pagado");
});

test("tapping a table on the venue map selects it", () => {
  let picked = 0;
  render(
    <VenueMap
      mesas={[{ lugar_id: 4, nombre: "Mesa 4", plano_x: 10, plano_y: 50, estado: "cuenta" }]}
      onSelect={(id) => (picked = id)}
    />,
  );
  fireEvent.click(screen.getByRole("button", { name: /Mesa 4: Pidió la cuenta/ }));
  expect(picked).toBe(4);
});

test("the theme toggle switches data-theme on html", () => {
  render(
    <AppShell current="/negocio">
      <p>x</p>
    </AppShell>,
  );
  const toggle = screen.getByRole("button", { name: /Cambiar a tema/ });
  fireEvent.click(toggle);
  const first = document.documentElement.dataset.theme;
  fireEvent.click(screen.getByRole("button", { name: /Cambiar a tema/ }));
  expect(document.documentElement.dataset.theme).not.toBe(first);
  expect(["claro", "oscuro"]).toContain(first);
});

test("a malformed token never throws: no match, falls back to the landing", () => {
  expect(() => matchPath("/l/:token", "/l/%")).not.toThrow();
  expect(matchPath("/l/:token", "/l/%")).toBeNull();
  expect(matchPath("/l/:token", "/l/a%20b")).toEqual({ token: "a b" });
  expect(resolve("/l/%").route.path).toBe("/");
});

test("without WebGL or with reduced motion the map is the still SVG, not the three.js stage", () => {
  const real = window.matchMedia;
  window.matchMedia = ((q: string) => ({ matches: q.includes("reduce"), media: q, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  try {
    expect(canUseStage()).toBe(false);
    const { container } = render(<VenueMap mesas={[{ lugar_id: 1, nombre: "Mesa 1", plano_x: 0, plano_y: 0, estado: "libre" }]} />);
    expect(container.querySelector("svg[aria-label='Mapa del local']")).not.toBeNull();
    expect(container.querySelector("[data-stage='three']")).toBeNull();
  } finally {
    window.matchMedia = real;
  }
});
