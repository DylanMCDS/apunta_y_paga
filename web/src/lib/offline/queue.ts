export type QueuedItem = {
  seq: number;
  kind: "pedido" | "efectivo";
  path: string;
  body: string;
  idempotencyKey: string;
};
export type NewItem = Omit<QueuedItem, "seq">;
export type Store = {
  add(item: NewItem): Promise<void>;
  all(): Promise<QueuedItem[]>;
  remove(seq: number): Promise<void>;
};

// Fake used by tests and as the fallback when IndexedDB is unavailable.
export function memoryStore(): Store {
  let next = 1;
  let items: QueuedItem[] = [];
  return {
    add: async (item) => {
      items.push({ ...item, seq: next++ });
    },
    all: async () => [...items],
    remove: async (seq) => {
      items = items.filter((item) => item.seq !== seq);
    },
  };
}

const request = <T>(req: IDBRequest<T>) =>
  new Promise<T>((resolve, reject) => {
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });

// Durable store: the queue survives a closed tab or a restarted phone.
export function indexedDbStore(name = "apunta-y-paga-cola"): Store {
  const abrir = () =>
    new Promise<IDBDatabase>((resolve, reject) => {
      const open = indexedDB.open(name, 1);
      open.onupgradeneeded = () => open.result.createObjectStore("cola", { keyPath: "seq", autoIncrement: true });
      open.onsuccess = () => resolve(open.result);
      open.onerror = () => reject(open.error);
    });
  const tienda = async (modo: IDBTransactionMode) => (await abrir()).transaction("cola", modo).objectStore("cola");
  return {
    add: async (item) => {
      await request((await tienda("readwrite")).add(item));
    },
    all: async () => ((await request((await tienda("readonly")).getAll())) as QueuedItem[]).sort((a, b) => a.seq - b.seq),
    remove: async (seq) => {
      await request((await tienda("readwrite")).delete(seq));
    },
  };
}

export function createQueue(store: Store) {
  let replaying: Promise<void> | undefined;
  async function drain(send: (item: QueuedItem) => Promise<number>) {
    for (const item of await store.all()) {
      let status: number;
      try {
        status = await send(item);
      } catch {
        return; // Still offline: keep this item and the ones after it, in order.
      }
      if (status >= 500) return;
      // 2xx done; 4xx the server refused it, retrying the same key would only repeat the refusal.
      await store.remove(item.seq);
    }
  }
  return {
    enqueue: (item: NewItem) => store.add(item),
    size: async () => (await store.all()).length,
    replay(send: (item: QueuedItem) => Promise<number>) {
      replaying ??= drain(send).finally(() => {
        replaying = undefined;
      });
      return replaying;
    },
  };
}

export const colaGlobal = createQueue(typeof indexedDB === "undefined" ? memoryStore() : indexedDbStore());

export async function enviarEncolado(item: QueuedItem): Promise<number> {
  const response = await fetch(`/api${item.path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "Idempotency-Key": item.idempotencyKey },
    body: item.body,
  });
  return response.status;
}
