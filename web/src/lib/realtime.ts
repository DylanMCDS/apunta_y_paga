import { useEffect, useRef, useState } from "react";

// JSON WebSocket hook. `topic` is e.g. "negocio:1" or "sesion:7"; the server path is /api/ws/<topic>.
export function useRealtime<T = unknown>(topic: string | null): { last: T | null; connected: boolean } {
  const [last, setLast] = useState<T | null>(null);
  const [connected, setConnected] = useState(false);
  const retry = useRef(0);

  useEffect(() => {
    if (!topic) return;
    let socket: WebSocket | null = null;
    let timer: ReturnType<typeof setTimeout> | undefined;
    let closed = false;

    const open = () => {
      const scheme = location.protocol === "https:" ? "wss" : "ws";
      socket = new WebSocket(`${scheme}://${location.host}/api/ws/${topic}`);
      socket.onopen = () => {
        retry.current = 0;
        setConnected(true);
      };
      socket.onmessage = (message) => {
        try {
          setLast(JSON.parse(message.data) as T);
        } catch {
          /* ignore non-JSON frames */
        }
      };
      socket.onclose = () => {
        setConnected(false);
        if (closed) return;
        retry.current += 1;
        timer = setTimeout(open, Math.min(1000 * retry.current, 5000));
      };
    };

    open();
    return () => {
      closed = true;
      clearTimeout(timer);
      socket?.close();
    };
  }, [topic]);

  return { last, connected };
}
