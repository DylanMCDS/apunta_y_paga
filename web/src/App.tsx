import { useEffect, useState } from "react";

import { api } from "./lib/api";

// Placeholder home: APY-003 (design lock) restyles it and wraps features in the shell.
export default function App() {
  const [status, setStatus] = useState<string>("comprobando…");

  useEffect(() => {
    api<{ status: string }>("/health")
      .then((body) => setStatus(body.status))
      .catch(() => setStatus("sin conexión"));
  }, []);

  return (
    <main className="mx-auto min-h-[100dvh] max-w-7xl px-4 py-12 font-sans">
      <h1 className="text-2xl font-semibold">Apunta y Paga</h1>
      <p>
        Estado del servidor: <span data-testid="health">{status}</span>
      </p>
    </main>
  );
}
