import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { Cuenta } from "./Cuenta";

afterEach(() => vi.unstubAllGlobals());

const body = { total: 18400, propina: 1840, partes: { "1": 10120, "2": 10120 }, negocio: "El Fogón", lugar: "Mesa 4" };

function stub() {
  const fetchMock = vi.fn().mockResolvedValue({ ok: true, json: async () => body });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

test("cuenta_screen_offers_four_modes", async () => {
  const fetchMock = stub();
  render(<Cuenta sesionId="1" />);
  const grupo = screen.getByRole("group", { name: "División" });
  for (const name of ["Partes iguales", "Por consumo", "Yo pago todo", "Monto libre"]) {
    expect(grupo).toContainElement(screen.getByRole("button", { name }));
  }

  // "Yo pago todo": pick who pays, the preview and the request carry pagador_id
  await waitFor(() => expect(screen.getByText("Persona 2")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "Yo pago todo" }));
  fireEvent.change(await screen.findByLabelText("Quién paga"), { target: { value: "2" } });
  fireEvent.click(screen.getByRole("button", { name: "Pedir la cuenta" }));
  await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/pedir-cuenta"))).toBe(true));
  const post = fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/pedir-cuenta"))!;
  expect(JSON.parse(post[1].body)).toEqual({ propina_pct: 10, modo: "uno_paga", pagador_id: 2 });
});

test("monto libre sends the typed amounts in cents", async () => {
  const fetchMock = stub();
  render(<Cuenta sesionId="1" />);
  await waitFor(() => expect(screen.getByText("Persona 2")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "Monto libre" }));
  fireEvent.change(await screen.findByLabelText("Monto de Persona 2"), { target: { value: "50.25" } });
  fireEvent.click(screen.getByRole("button", { name: "Pedir la cuenta" }));
  await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/pedir-cuenta"))).toBe(true));
  const post = fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/pedir-cuenta"))!;
  expect(JSON.parse(post[1].body)).toEqual({ propina_pct: 10, modo: "monto_libre", montos: { "2": 5025 } });
  // Persona 1 is the first at the table and takes the remainder: no input for them
  expect(screen.queryByLabelText("Monto de Persona 1")).toBeNull();
});

test("monto libre blocks an invalid amount instead of dropping it", async () => {
  const fetchMock = stub();
  render(<Cuenta sesionId="1" />);
  await waitFor(() => expect(screen.getByText("Persona 2")).toBeInTheDocument());
  fireEvent.click(screen.getByRole("button", { name: "Monto libre" }));
  fireEvent.change(await screen.findByLabelText("Monto de Persona 2"), { target: { value: "-50" } });
  expect(screen.getByRole("alert")).toHaveTextContent("monto válido");
  const pedir = screen.getByRole("button", { name: "Pedir la cuenta" });
  expect(pedir).toBeDisabled();
  fireEvent.click(pedir);
  expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/pedir-cuenta"))).toBe(false);
  // blank is optional again
  fireEvent.change(screen.getByLabelText("Monto de Persona 2"), { target: { value: "" } });
  expect(pedir).not.toBeDisabled();
});

test("monto libre and yo pago todo cannot be confirmed before the participants are known", async () => {
  vi.stubGlobal("fetch", vi.fn().mockImplementation(() => new Promise(() => {}))); // preview never returns
  render(<Cuenta sesionId="1" />);
  for (const modo of ["Monto libre", "Yo pago todo"]) {
    fireEvent.click(screen.getByRole("button", { name: modo }));
    expect(screen.getByRole("button", { name: "Pedir la cuenta" })).toBeDisabled();
  }
  fireEvent.click(screen.getByRole("button", { name: "Partes iguales" }));
  expect(screen.getByRole("button", { name: "Pedir la cuenta" })).not.toBeDisabled();
});

test("yo pago todo clicked before the first preview returns still offers who pays", async () => {
  // like the real API: a uno_paga preview without pagador_id is a 422
  const fetchMock = vi.fn().mockImplementation(async (url: string) => {
    if (String(url).includes("modo=uno_paga") && !String(url).includes("pagador_id")) return { ok: false, status: 422, json: async () => ({}) };
    return { ok: true, json: async () => body };
  });
  vi.stubGlobal("fetch", fetchMock);
  render(<Cuenta sesionId="1" />);
  fireEvent.click(screen.getByRole("button", { name: "Yo pago todo" }));
  fireEvent.change(await screen.findByLabelText("Quién paga"), { target: { value: "2" } });
  fireEvent.click(screen.getByRole("button", { name: "Pedir la cuenta" }));
  await waitFor(() => expect(fetchMock.mock.calls.some((c) => String(c[0]).endsWith("/pedir-cuenta"))).toBe(true));
  const post = fetchMock.mock.calls.find((c) => String(c[0]).endsWith("/pedir-cuenta"))!;
  expect(JSON.parse(post[1].body)).toEqual({ propina_pct: 10, modo: "uno_paga", pagador_id: 2 });
});
