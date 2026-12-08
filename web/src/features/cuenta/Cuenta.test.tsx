import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Cuenta } from "./Cuenta";

afterEach(() => vi.unstubAllGlobals());

test("asking for the bill shows each person's amount", async () => {
  const fetchMock = vi.fn().mockResolvedValue({
    ok: true,
    json: async () => ({ total: 18400, propina: 1840, partes: { "1": 10120, "2": 10120 }, negocio: "El Fogón", lugar: "Mesa 4" }),
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Cuenta sesionId="1" />);
  fireEvent.click(screen.getByRole("button", { name: "10%" }));
  fireEvent.click(screen.getByRole("button", { name: "Pedir la cuenta" }));
  await waitFor(() => expect(screen.getAllByTestId("parte")).toHaveLength(2));
  expect(screen.getAllByTestId("parte")[0].textContent).toBe("$101.20");
  expect(fetchMock.mock.calls[0][0]).toBe("/api/sesiones/1/pedir-cuenta");
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ propina_pct: 10 });
});

test("a second request shows the refusal", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ ok: false, status: 409, statusText: "Conflict" }));
  render(<Cuenta sesionId="1" />);
  fireEvent.click(screen.getByRole("button", { name: "Pedir la cuenta" }));
  expect((await screen.findByRole("alert")).textContent).toContain("ya fue pedida");
});

test("a late preview for an old tip never overwrites the current one", async () => {
  let releaseOld: () => void = () => {};
  const body = (pct: number) => ({ ok: true, json: async () => ({ total: 18400, propina: Math.round((18400 * pct) / 100), partes: { "1": 18400 }, negocio: "El Fogón", lugar: "Mesa 4" }) });
  const fetchMock = vi.fn((url: string) => {
    if (url.includes("propina_pct=10")) return new Promise((r) => (releaseOld = () => r(body(10))));
    return Promise.resolve(body(20));
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Cuenta sesionId="1" />);
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
  fireEvent.click(screen.getByRole("button", { name: "20%" }));
  expect((await screen.findByTestId("previa-total")).textContent).toBe("$220.80");
  releaseOld();
  await new Promise((r) => setTimeout(r, 20));
  expect(screen.getByTestId("previa-total").textContent).toBe("$220.80");
});
