import { useCallback, useEffect, useState } from "react";

// Two themes, one system: "claro" (Paper & ink) and "oscuro" (Night ledger).
// No stored choice = follow prefers-color-scheme. The toggle writes [data-theme] on <html>.
export type Tema = "claro" | "oscuro";
const KEY = "aya-tema";

function systemTema(): Tema {
  return typeof matchMedia === "function" && matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro";
}

function storedTema(): Tema | null {
  try {
    const v = localStorage.getItem(KEY);
    return v === "claro" || v === "oscuro" ? v : null;
  } catch {
    return null;
  }
}

export function useTema(): { tema: Tema; alternar: () => void } {
  const [tema, setTema] = useState<Tema>(() => storedTema() ?? systemTema());

  useEffect(() => {
    if (storedTema()) document.documentElement.dataset.theme = tema;
  }, [tema]);

  const alternar = useCallback(() => {
    setTema((t) => {
      const next: Tema = t === "claro" ? "oscuro" : "claro";
      try {
        localStorage.setItem(KEY, next);
      } catch {
        /* private mode: the choice lasts this visit */
      }
      document.documentElement.dataset.theme = next;
      return next;
    });
  }, []);

  return { tema, alternar };
}
