import { useCallback, useEffect, useRef, useState, type KeyboardEvent, type PointerEvent as RPointerEvent } from "react";

import { api } from "../../lib/api";
import { Button, PageHeader, PageLayout, SectionHeader, Surface } from "../../lib/ui";
import { avanzarExacto, contarPaso, type Pasos, type Punto } from "./walk";

// Floor plan editor (APY-082). Recipe: map + panel. Plan units 0..100; saves through the APY-060 API.

type Mesa = { lugar_id: number; nombre: string; plano_x: number; plano_y: number };
type Persona = { id: number; nombre: string };

const clamp = (n: number) => Math.min(100, Math.max(0, Math.round(n)));
const json = (method: string, body: unknown): RequestInit => ({ method, body: JSON.stringify(body) });

export function Plano() {
  const [mesas, setMesas] = useState<Mesa[]>([]);
  const [personal, setPersonal] = useState<Persona[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [sel, setSel] = useState<number | null>(null);
  const [caja, setCaja] = useState<Punto | null>(null);
  const [poniendoCaja, setPoniendoCaja] = useState(false);
  const [drag, setDrag] = useState<number | null>(null);
  const [nombre, setNombre] = useState("");
  const [nuevo, setNuevo] = useState("");
  const [elegidos, setElegidos] = useState<number[]>([]);
  // walk mode
  const [caminando, setCaminando] = useState(false);
  const [pos, setPos] = useState<Punto>({ x: 50, y: 50 });
  const [rumbo, setRumbo] = useState(0);
  const [propuestas, setPropuestas] = useState<Record<number, Punto>>({});
  const pasos = useRef<Pasos>({ cuenta: 0, ultimoMs: 0 });
  const rumboRef = useRef(0);
  const gridRef = useRef<HTMLDivElement>(null);
  const moved = useRef(false);
  const panelRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (sel !== null) panelRef.current?.scrollIntoView?.({ block: "nearest", behavior: "auto" });
  }, [sel]);

  const cargar = useCallback(() => {
    api<{ mesas: Mesa[] }>("/negocio/mapa")
      .then((b) => setMesas(b.mesas))
      .catch(() => setError("No pudimos cargar el plano. Reintenta en un momento."));
  }, []);
  useEffect(cargar, [cargar]);
  useEffect(() => {
    api<Persona[]>("/negocio/personal").then(setPersonal).catch(() => setPersonal([]));
  }, []);

  const guardar = useCallback((p: Promise<unknown>) => {
    setError(null);
    return p.catch(() => setError("No se pudo guardar. Intenta de nuevo."));
  }, []);

  const mover = useCallback(
    (id: number, x: number, y: number) => {
      setMesas((ms) => ms.map((m) => (m.lugar_id === id ? { ...m, plano_x: x, plano_y: y } : m)));
      return guardar(api(`/negocio/lugares/${id}`, json("PATCH", { x, y })));
    },
    [guardar],
  );

  const guardarCaja = useCallback(
    (p: Punto) => {
      setCaja(p);
      return guardar(api("/negocio/plano", json("PUT", { caja: p, rotacion: 0, ancho: 100, alto: 100 })));
    },
    [guardar],
  );

  const aPlano = (e: { clientX: number; clientY: number }): Punto | null => {
    const r = gridRef.current?.getBoundingClientRect();
    if (!r || !r.width || !r.height) return null;
    return { x: clamp(((e.clientX - r.left) / r.width) * 100), y: clamp(((e.clientY - r.top) / r.height) * 100) };
  };

  const onMove = (e: RPointerEvent) => {
    if (drag === null) return;
    const p = aPlano(e);
    if (!p) return;
    moved.current = true;
    setMesas((ms) => ms.map((m) => (m.lugar_id === drag ? { ...m, plano_x: p.x, plano_y: p.y } : m)));
  };
  const onUp = (e: RPointerEvent) => {
    if (drag === null) return;
    const id = drag;
    setDrag(null);
    const p = aPlano(e);
    if (p && moved.current) void mover(id, p.x, p.y);
  };
  const onGridClick = (e: { clientX: number; clientY: number }) => {
    if (!poniendoCaja) return;
    const p = aPlano(e);
    if (!p) return;
    setPoniendoCaja(false);
    void guardarCaja(p);
  };

  const flecha = (e: KeyboardEvent, p: Punto, fn: (x: number, y: number) => void) => {
    const d: Record<string, [number, number]> = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] };
    const v = d[e.key];
    if (!v) return;
    e.preventDefault();
    const s = e.shiftKey ? 5 : 1;
    fn(clamp(p.x + v[0] * s), clamp(p.y + v[1] * s));
  };

  // walk mode: step counter from the accelerometer, heading from the compass; both optional (manual buttons always work)
  useEffect(() => {
    if (!caminando) return;
    const onMotion = (e: DeviceMotionEvent) => {
      const a = e.accelerationIncludingGravity;
      if (!a) return;
      const prev = pasos.current;
      pasos.current = contarPaso(prev, Math.hypot(a.x ?? 0, a.y ?? 0, a.z ?? 0), Date.now());
      if (pasos.current.cuenta !== prev.cuenta) setPos((p) => avanzarExacto(p, 1, rumboRef.current));
    };
    const onOrient = (e: DeviceOrientationEvent) => {
      const h = (e as DeviceOrientationEvent & { webkitCompassHeading?: number }).webkitCompassHeading ?? (e.alpha === null ? null : 360 - e.alpha);
      if (h !== null && h !== undefined) {
        rumboRef.current = Math.round(h);
        setRumbo(Math.round(h));
      }
    };
    window.addEventListener("devicemotion", onMotion);
    window.addEventListener("deviceorientation", onOrient);
    return () => {
      window.removeEventListener("devicemotion", onMotion);
      window.removeEventListener("deviceorientation", onOrient);
    };
  }, [caminando]);

  const empezarCaminata = () => {
    setPos(caja ?? { x: 50, y: 50 });
    setPropuestas({});
    pasos.current = { cuenta: 0, ultimoMs: 0 };
    setCaminando(true);
  };
  const confirmar = async () => {
    const lista = Object.entries(propuestas);
    for (const [id, p] of lista) await mover(Number(id), Math.round(p.x), Math.round(p.y));
    setPropuestas({});
    setCaminando(false);
  };

  const mesa = mesas.find((m) => m.lugar_id === sel);
  useEffect(() => {
    setNombre(mesa?.nombre ?? "");
    setElegidos([]);
  }, [mesa?.lugar_id]); // eslint-disable-line react-hooks/exhaustive-deps

  const agregar = async () => {
    if (!nuevo.trim()) return;
    await guardar(api("/negocio/lugares", json("POST", { nombre: nuevo.trim(), tipo: "mesa", x: 50, y: 50 })));
    setNuevo("");
    cargar();
  };
  const quitar = async () => {
    if (!mesa) return;
    await guardar(api(`/negocio/lugares/${mesa.lugar_id}`, { method: "DELETE" }));
    setSel(null);
    cargar();
  };

  return (
    <PageLayout
      recipe="map"
      header={<PageHeader title="Plano del local" subtitle={`${mesas.length} lugares · arrastra o usa las flechas`} />}
      stage={
        <div className="rounded-[var(--radius-lg)] border border-line bg-sunken p-2 md:p-4">
          <div
            ref={gridRef}
            role="application"
            aria-label="Plano del local"
            onPointerMove={onMove}
            onPointerUp={onUp}
            onClick={onGridClick}
            style={{ maxWidth: "min(640px, calc(100vh - 220px))" }}
            className={`relative mx-auto aspect-square w-full touch-none rounded-[var(--radius-md)] border border-line bg-surface ${poniendoCaja ? "cursor-crosshair" : ""}`}
          >
            <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 h-full w-full text-line">
              {[10, 20, 30, 40, 50, 60, 70, 80, 90].map((n) => (
                <g key={n} stroke="currentColor" strokeWidth={0.15} strokeDasharray="0.4 1.6" strokeLinecap="round">
                  <line x1={n} y1={0} x2={n} y2={100} />
                  <line x1={0} y1={n} x2={100} y2={n} />
                </g>
              ))}
            </svg>
            {caja && (
              <button
                type="button"
                aria-label={`Caja en ${caja.x}, ${caja.y}`}
                onKeyDown={(e) => flecha(e, caja, (x, y) => void guardarCaja({ x, y }))}
                className="absolute flex h-8 w-8 -translate-x-1/2 -translate-y-1/2 items-center justify-center rounded-full bg-accent text-xs font-bold text-white focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                style={{ left: `${caja.x}%`, top: `${caja.y}%` }}
              >
                $
              </button>
            )}
            {mesas.map((m) => (
              <button
                key={m.lugar_id}
                type="button"
                aria-label={`${m.nombre} (${m.plano_x}, ${m.plano_y})`}
                aria-pressed={sel === m.lugar_id}
                onPointerDown={(e) => {
                  moved.current = false;
                  setDrag(m.lugar_id);
                  (e.target as Element).setPointerCapture?.(e.pointerId);
                }}
                onClick={(e) => {
                  if (poniendoCaja) return;
                  e.stopPropagation();
                  setSel(m.lugar_id);
                }}
                onKeyDown={(e) => flecha(e, { x: m.plano_x, y: m.plano_y }, (x, y) => void mover(m.lugar_id, x, y))}
                className={`absolute min-h-9 min-w-12 -translate-x-1/2 -translate-y-1/2 rounded-[var(--radius-md)] border px-2 text-xs font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
                  sel === m.lugar_id ? "border-accent bg-accent text-white" : "border-accent/30 bg-accent-soft text-text"
                }`}
                style={{ left: `${m.plano_x}%`, top: `${m.plano_y}%` }}
              >
                {m.nombre}
              </button>
            ))}
            {caminando && (
              <span
                aria-hidden
                className="absolute h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-accent bg-surface"
                style={{ left: `${pos.x}%`, top: `${pos.y}%` }}
              />
            )}
            {Object.entries(propuestas).map(([id, p]) => (
              <span
                key={id}
                aria-hidden
                className="absolute h-4 w-4 -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-dashed border-accent"
                style={{ left: `${p.x}%`, top: `${p.y}%` }}
              />
            ))}
          </div>
        </div>
      }
      panel={
        <>
          {error && (
            <p role="alert" className="rounded-[var(--radius-md)] border border-line bg-surface p-3 text-sm text-text">
              {error}
            </p>
          )}
          <Surface size="sm">
            <SectionHeader title="Lugares" size="sm" />
            <div className="mt-3 flex flex-wrap gap-2">
              <input
                aria-label="Nombre del lugar nuevo"
                value={nuevo}
                onChange={(e) => setNuevo(e.target.value)}
                placeholder="Mesa 9"
                className="h-9 min-w-0 flex-1 rounded-full border border-line bg-surface px-4 text-sm text-text"
              />
              <Button size="sm" variant={sel !== null ? "secondary" : "primary"} onClick={() => void agregar()}>
                Agregar mesa
              </Button>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button size="sm" aria-pressed={poniendoCaja} onClick={() => setPoniendoCaja((v) => !v)}>
                {poniendoCaja ? "Toca el plano para la caja" : "Marcar la caja"}
              </Button>
              <Button size="sm" onClick={caminando ? () => setCaminando(false) : empezarCaminata}>
                {caminando ? "Dejar de caminar" : "Caminar el local"}
              </Button>
            </div>
          </Surface>

          {mesa ? (
            <Surface size="sm">
              <div ref={panelRef} />
              <SectionHeader title={mesa.nombre} size="sm" />
              <div className="mt-3 flex flex-wrap gap-2">
                <input
                  aria-label="Nombre"
                  value={nombre}
                  onChange={(e) => setNombre(e.target.value)}
                  className="h-9 min-w-0 flex-1 rounded-full border border-line bg-surface px-4 text-sm text-text"
                />
                <button
                  type="button"
                  className="px-2 text-sm font-semibold text-text-2 underline-offset-2 hover:underline"
                  onClick={() => {
                    const n = nombre.trim();
                    if (!n) return;
                    setMesas((ms) => ms.map((m) => (m.lugar_id === mesa.lugar_id ? { ...m, nombre: n } : m)));
                    void guardar(api(`/negocio/lugares/${mesa.lugar_id}`, json("PATCH", { nombre: n })));
                  }}
                >
                  Renombrar
                </button>
                <button type="button" className="px-2 text-sm font-semibold text-text-2 underline-offset-2 hover:underline" onClick={() => void quitar()}>
                  Quitar mesa
                </button>
              </div>
              <fieldset className="mt-4">
                <legend className="text-sm font-semibold">Quién atiende esta mesa</legend>
                <p className="mt-1 text-xs text-text-2">Al guardar se reemplaza la asignación actual.</p>
                {personal.length === 0 && <p className="mt-2 text-sm text-text-2">Aún no hay personal.</p>}
                {personal.map((p) => (
                  <label key={p.id} className="mt-2 flex items-center gap-2 text-sm">
                    <input
                      type="checkbox"
                      checked={elegidos.includes(p.id)}
                      onChange={(e) => setElegidos((l) => (e.target.checked ? [...l, p.id] : l.filter((i) => i !== p.id)))}
                    />
                    {p.nombre}
                  </label>
                ))}
                <div className="mt-3">
                  <Button size="sm" variant="primary" onClick={() => void guardar(api(`/negocio/lugares/${mesa.lugar_id}/personal`, json("PUT", { personal_ids: elegidos })))}>
                    Guardar personal
                  </Button>
                </div>
              </fieldset>
            </Surface>
          ) : (
            <Surface size="sm">
              <p className="text-sm text-text-2">Elige una mesa del plano para renombrarla, quitarla o asignar personal.</p>
            </Surface>
          )}

          {caminando && (
            <Surface size="sm">
              <SectionHeader title="Caminar el local" size="sm" aside={`${Math.round(pos.x)}, ${Math.round(pos.y)}`} />
              <p className="mt-2 text-xs text-text-2">
                Parte de la caja y camina hasta cada mesa. Contamos tus pasos y el rumbo; tú confirmas las posiciones. Sin sensores, usa los botones.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <label className="text-sm" htmlFor="rumbo">
                  Rumbo (grados)
                </label>
                <input
                  id="rumbo"
                  type="number"
                  min={0}
                  max={359}
                  value={rumbo}
                  onChange={(e) => {
                    const v = Number(e.target.value) || 0;
                    rumboRef.current = v;
                    setRumbo(v);
                  }}
                  className="h-9 w-24 rounded-full border border-line bg-surface px-3 text-sm text-text"
                />
                <Button size="sm" onClick={() => setPos((p) => avanzarExacto(p, 1, rumbo))}>
                  Dar un paso
                </Button>
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                {mesas.map((m) => (
                  <Button key={m.lugar_id} size="sm" onClick={() => setPropuestas((s) => ({ ...s, [m.lugar_id]: { x: pos.x, y: pos.y } }))}>
                    {`Marcar ${m.nombre} aquí`}
                  </Button>
                ))}
              </div>
              <ul className="mt-3 text-sm">
                {Object.entries(propuestas).map(([id, p]) => (
                  <li key={id}>{`${mesas.find((m) => m.lugar_id === Number(id))?.nombre} → ${Math.round(p.x)}, ${Math.round(p.y)}`}</li>
                ))}
              </ul>
              <div className="mt-3">
                <Button size="sm" variant="primary" disabled={Object.keys(propuestas).length === 0} onClick={() => void confirmar()}>
                  Confirmar posiciones
                </Button>
              </div>
            </Surface>
          )}
        </>
      }
    />
  );
}
