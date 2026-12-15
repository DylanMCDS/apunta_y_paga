import { describe, expect, it } from "vitest";

import { createQueue, memoryStore } from "./queue";

const pedido = (clave: string, path = "/sesiones/7/cargos") => ({
  kind: "pedido" as const,
  path,
  body: JSON.stringify({ lineas: [{ producto_id: 1, cantidad: 2 }] }),
  idempotencyKey: clave,
});

describe("cola sin conexión", () => {
  it("offline_order_is_queued", async () => {
    const cola = createQueue(memoryStore());
    await cola.enqueue(pedido("k1"));
    await cola.enqueue({ ...pedido("k2"), kind: "efectivo", path: "/sesiones/7/efectivo" });
    expect(await cola.size()).toBe(2);
  });

  it("queue_replays_in_order_when_online", async () => {
    const cola = createQueue(memoryStore());
    await cola.enqueue(pedido("k1"));
    await cola.enqueue(pedido("k2"));
    await cola.enqueue(pedido("k3"));
    const enviados: string[] = [];
    await cola.replay(async (item) => {
      enviados.push(item.idempotencyKey);
      return 201;
    });
    expect(enviados).toEqual(["k1", "k2", "k3"]);
    expect(await cola.size()).toBe(0);
  });

  it("queue_stops_on_network_failure_and_keeps_order", async () => {
    const cola = createQueue(memoryStore());
    await cola.enqueue(pedido("k1"));
    await cola.enqueue(pedido("k2"));
    await cola.replay(async () => {
      throw new TypeError("offline");
    });
    expect(await cola.size()).toBe(2);
  });

  it("replay_uses_same_idempotency_key", async () => {
    const cola = createQueue(memoryStore());
    await cola.enqueue(pedido("clave-fija"));
    let intentos = 0;
    const claves: string[] = [];
    const enviar = async (item: { idempotencyKey: string }) => {
      claves.push(item.idempotencyKey);
      if (++intentos === 1) throw new TypeError("offline");
      return 201;
    };
    await cola.replay(enviar);
    await cola.replay(enviar);
    expect(claves).toEqual(["clave-fija", "clave-fija"]);
    expect(await cola.size()).toBe(0);
  });
});
