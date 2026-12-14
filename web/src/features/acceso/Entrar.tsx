import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import { BrandMark, Button, Surface } from "../../lib/ui";

const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9"];
const MAX_PIN = 6;

async function login(telefono: string, pin: string): Promise<void> {
  const response = await fetch("/api/auth/personal/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ telefono, pin }),
  });
  if (response.ok) return;
  const body = (await response.json().catch(() => ({}))) as { detail?: string };
  throw new Error(response.status === 429 ? "Demasiados intentos. Espera unos minutos." : (body.detail ?? "No se pudo entrar"));
}

export function Entrar() {
  const [negocio, setNegocio] = useState("");
  const [telefono, setTelefono] = useState("");
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<{ nombre: string }>("/auth/personal/negocio")
      .then((b) => setNegocio(b.nombre))
      .catch(() => setNegocio(""));
  }, []);

  const press = (d: string) => {
    setError("");
    setPin((p) => (p.length < MAX_PIN ? p + d : p));
  };

  const submit = async () => {
    setBusy(true);
    setError("");
    try {
      await login(telefono.replace(/\D/g, ""), pin);
      window.location.assign("/negocio");
    } catch (e) {
      setError((e as Error).message);
      setPin("");
    } finally {
      setBusy(false);
    }
  };

  const ready = telefono.replace(/\D/g, "").length >= 10 && pin.length >= 4 && !busy;

  return (
    <main className="mx-auto flex min-h-dvh w-full max-w-sm flex-col justify-center gap-6 px-4 py-8">
      <div className="flex flex-col items-center gap-3 text-center">
        <BrandMark />
        <h1 className="text-2xl font-semibold leading-tight">{negocio || "Apunta y Cobra"}</h1>
        <p className="text-sm text-text-2">Entra con tu teléfono y tu PIN</p>
      </div>
      <Surface>
        <label className="block text-sm font-medium" htmlFor="telefono">
          Teléfono
        </label>
        <input
          id="telefono"
          inputMode="tel"
          autoComplete="tel"
          value={telefono}
          onChange={(e) => setTelefono(e.target.value)}
          className="mt-1 h-12 w-full rounded-[var(--radius-md)] border border-line bg-sunken px-3 text-base"
        />
        <div className="mt-5 flex justify-center gap-3" aria-label={`PIN, ${pin.length} dígitos`}>
          {Array.from({ length: MAX_PIN }, (_, i) => (
            <span
              key={i}
              className={`size-3 rounded-full border border-line ${i < pin.length ? "bg-accent" : "bg-sunken"}`}
            />
          ))}
        </div>
        <div className="mt-5 grid grid-cols-3 gap-2">
          {KEYS.map((d) => (
            <Button key={d} onClick={() => press(d)} aria-label={d}>
              {d}
            </Button>
          ))}
          <Button variant="ghost" onClick={() => setPin((p) => p.slice(0, -1))} aria-label="Borrar">
            ⌫
          </Button>
          <Button onClick={() => press("0")} aria-label="0">
            0
          </Button>
          <Button variant="primary" disabled={!ready} onClick={submit} aria-label="Entrar">
            Entrar
          </Button>
        </div>
        {error && (
          <p role="alert" className="mt-4 text-center text-sm text-danger">
            {error}
          </p>
        )}
      </Surface>
    </main>
  );
}
