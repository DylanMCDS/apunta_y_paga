import { render, screen } from "@testing-library/react";
import { expect, test, vi } from "vitest";

import App from "./App";

test("home shows the api health status", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok" }))));
  render(<App />);
  expect(await screen.findByText("ok")).toBeInTheDocument();
});
