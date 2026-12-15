import { useCallback, useEffect, useState } from "react";

import { colaGlobal, enviarEncolado } from "./queue";

// Online flag + queue size; replays the queue (in order) whenever the connection returns.
export function useOffline() {
  const [online, setOnline] = useState(() => navigator.onLine);
  const [pendientes, setPendientes] = useState(0);

  const refrescar = useCallback(async () => setPendientes(await colaGlobal.size()), []);
  const reenviar = useCallback(async () => {
    await colaGlobal.replay(enviarEncolado);
    await refrescar();
  }, [refrescar]);

  useEffect(() => {
    const alVolver = () => {
      setOnline(true);
      void reenviar();
    };
    const alIrse = () => setOnline(false);
    window.addEventListener("online", alVolver);
    window.addEventListener("offline", alIrse);
    void (navigator.onLine ? reenviar() : refrescar());
    return () => {
      window.removeEventListener("online", alVolver);
      window.removeEventListener("offline", alIrse);
    };
  }, [reenviar, refrescar]);

  return { online, pendientes, refrescar };
}
