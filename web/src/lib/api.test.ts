import { afterEach, expect, test, vi } from "vitest";

import { api } from "./api";

afterEach(() => vi.unstubAllGlobals());

test("api prefixes /api and parses json", async () => {
  const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ status: "ok" })));
  vi.stubGlobal("fetch", fetchMock);
  expect(await api("/health")).toEqual({ status: "ok" });
  expect(fetchMock.mock.calls[0][0]).toBe("/api/health");
});

test("api throws on a non-ok response", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("x", { status: 500 })));
  await expect(api("/health")).rejects.toThrow("500");
});
