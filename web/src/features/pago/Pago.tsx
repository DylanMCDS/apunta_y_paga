import { useCallback, useEffect, useState, type ReactElement } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, DemoBadge, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

export type Ticket = {
  sesion_id: number;
  negocio: string;
  lugar: string;
  estado: string;
  lineas: { producto_id: number; nombre: string; cantidad: number; precio_unitario_cents: number; subtotal_cents: number }[];
  subtotal_cents: number;
  propina_cents: number;
  total_cents: number;
  referencias: string[];
  /** The customer's own share, from the server (?participante_id=): the paid cobro. */
  mi_parte?: { participante_id: number; monto_cents: number; propina_cents: number } | null;
};

/** The customer's own cobro before PAGADO, from GET /sesiones/{id}/mi-cobro. */
type MiCobro = {
  participante_id: number;
  estado: string;
  metodo: string;
  monto_cents: number;
  propina_cents: number;
  negocio: string;
  /** Stored by the charge when pey returned them; absent or null for a push-only cobro. */
  qr_url?: string | null;
  link_url?: string | null;
  demo_data?: boolean;
};

type ReissueResponse = {
  cobro: { monto: number };
  qr_modules: string[] | null;
  demo_data: boolean;
};

type Reissue = { kind: "idle" | "pending" | "error" } | { kind: "ready"; response: ReissueResponse };

type CardLink = { kind: "idle" | "pending" | "error" } | { kind: "ready"; url: string };

/** The push no longer collects: the customer needs another way to pay. */
const DEAD_PUSH = ["EXPIRADO", "RECHAZADO", "ERROR"];

type Props = {
  sesionId: string;
  /** Which customer is asking (the API identifies participants by id, as the cobrar body does). */
  participanteId?: string;
  /** Fallbacks for previews without a server: normally the amount comes from the API. */
  monto?: number;
  negocio?: string;
  metodo?: string;
  /** Cobro method fallbacks returned by POST /sesiones/{id}/cobrar. */
  qrUrl?: string;
  linkUrl?: string;
  /** The QR is a sample image (no real CoDi code): labelled on screen. */
  qrDemo?: boolean;
  /** Sample state: no server, labelled. */
  demo?: boolean;
};

const SAMPLE: Ticket = {
  sesion_id: 1,
  negocio: "El Fogón",
  lugar: "Mesa 4",
  estado: "PAGADA",
  lineas: [
    { producto_id: 1, nombre: "Taco al pastor", cantidad: 4, precio_unitario_cents: 2800, subtotal_cents: 11200 },
    { producto_id: 2, nombre: "Taco de suadero", cantidad: 2, precio_unitario_cents: 3000, subtotal_cents: 6000 },
    { producto_id: 3, nombre: "Horchata grande", cantidad: 1, precio_unitario_cents: 800, subtotal_cents: 800 },
    { producto_id: 4, nombre: "Jarrito", cantidad: 1, precio_unitario_cents: 400, subtotal_cents: 400 },
  ],
  subtotal_cents: 18400,
  propina_cents: 1840,
  total_cents: 20240,
  referencias: ["DEMO-0001"],
  mi_parte: { participante_id: 41, monto_cents: 10120, propina_cents: 920 },
};

type Load = { kind: "loading" } | { kind: "waiting" } | { kind: "error" } | { kind: "ticket"; ticket: Ticket };

/** A CoDi folio for people: letters and digits only, grouped by four ("DEMO-0001" -> "DEMO 0001"). */
export function folio(ref: string): string {
  return ref.replace(/[^A-Za-z0-9]/g, "").toUpperCase().match(/.{1,4}/g)?.join(" ") ?? ref;
}

/** The charge request as it looks in the bank app: a standalone visual beside the hero, pulsing only with motion allowed. */
function BankNotification({ negocio }: { negocio?: string }) {
  return (
    <div aria-hidden className="flex h-full flex-col justify-center gap-4 rounded-3xl border border-line bg-sunken p-5 shadow-sm">
      <span className="text-sm text-text-2">App de tu banco · ahora</span>
      <span className="flex items-center gap-3">
        <span className="grid size-12 shrink-0 place-items-center rounded-2xl bg-accent text-sm font-semibold text-accent-ink">
          CoDi
        </span>
        <span className="flex min-w-0 flex-col">
          <span className="font-semibold">Solicitud de cobro{negocio ? ` · ${negocio}` : ""}</span>
          <span className="text-sm text-text-2">Toca para aprobar el cobro</span>
        </span>
      </span>
      <span className="flex items-center gap-2 text-sm text-text-2">
        <span className="size-2.5 rounded-full bg-accent motion-safe:animate-pulse" />
        Esperando tu aprobación
      </span>
    </div>
  );
}

/** A stand-in for a CoDi QR when no image is given: a deterministic 21x21 module grid with the three finder squares. */
function SampleQR() {
  const cells: ReactElement[] = [];
  let seed = 7;
  const bit = () => {
    seed = (seed * 1103515245 + 12345) & 0x7fffffff;
    return (seed >> 16) & 1;
  };
  const finder = (x: number, y: number) => x < 7 && y < 7; // the three corner squares, drawn below
  for (let y = 0; y < 21; y++) {
    for (let x = 0; x < 21; x++) {
      const onFinderCorner = finder(x, y) || (x >= 14 && y < 7) || (x < 7 && y >= 14);
      if (onFinderCorner) continue;
      if (bit()) cells.push(<rect key={`${x}-${y}`} x={x} y={y} width="1" height="1" />);
    }
  }
  const corner = (x: number, y: number) => (
    <g key={`f${x}-${y}`}>
      <rect x={x} y={y} width="7" height="7" />
      <rect x={x + 1} y={y + 1} width="5" height="5" fill="#fff" /> {/* design-lint: ok · a QR must be pure black on white to scan in any theme */}
      <rect x={x + 2} y={y + 2} width="3" height="3" />
    </g>
  );
  return (
    <svg viewBox="0 0 21 21" role="img" aria-label="Código QR de CoDi (muestra)" className="size-28 rounded-lg bg-white p-1.5" shapeRendering="crispEdges">
      <g fill="#000"> {/* design-lint: ok · a QR must be pure black on white to scan in any theme */}
        {cells}
        {corner(0, 0)}
        {corner(14, 0)}
        {corner(0, 14)}
      </g>
    </svg>
  );
}

function CoDiQR({ modules }: { modules: string[] }) {
  const darkModules = modules.flatMap((row, y) =>
    Array.from(row.matchAll(/1/g), ({ index: x }) => `M${x} ${y}h1v1h-1z`),
  );
  return (
    <svg
      viewBox={`0 0 ${modules.length} ${modules.length}`}
      role="img"
      aria-label="Código QR de CoDi"
      className="aspect-square w-full max-w-74"
      shapeRendering="crispEdges"
    >
      <rect width="100%" height="100%" fill="white" />
      <path d={darkModules.join("")} fill="black" />
    </svg>
  );
}

function CopyLinkButton({ url }: { url: string }) {
  const [copied, setCopied] = useState(false);
  return (
    <Button
      size="sm"
      onClick={async () => {
        await navigator.clipboard.writeText(url);
        setCopied(true);
      }}
    >
      {copied ? "Enlace copiado" : "Copiar enlace"}
    </Button>
  );
}

export function Pago({ sesionId, participanteId, monto, negocio, metodo, qrUrl, linkUrl, qrDemo, demo }: Props) {
  const [load, setLoad] = useState<Load>(demo ? { kind: "ticket", ticket: SAMPLE } : { kind: "loading" });
  const [notReceived, setNotReceived] = useState(false);
  const [reissue, setReissue] = useState<Reissue>({ kind: "idle" });
  const [cobro, setCobro] = useState<MiCobro | null>(null);
  const [card, setCard] = useState<CardLink>({ kind: "idle" });
  const { last } = useRealtime<{ estado?: string }>(demo ? null : `sesion:${sesionId}`);

  const fetchCobro = useCallback(async () => {
    if (!participanteId) return;
    try {
      const response = await fetch(`/api/sesiones/${sesionId}/mi-cobro?participante_id=${participanteId}`);
      if (response.ok) setCobro((await response.json()) as MiCobro);
    } catch {
      // the hero falls back to the preview props
    }
  }, [sesionId, participanteId]);

  const fetchTicket = useCallback(async () => {
    try {
      const query = participanteId ? `?participante_id=${participanteId}` : "";
      const response = await fetch(`/api/sesiones/${sesionId}/ticket${query}`);
      if (response.status === 403) {
        void fetchCobro();
        return setLoad({ kind: "waiting" });
      }
      if (!response.ok) return setLoad({ kind: "error" });
      setLoad({ kind: "ticket", ticket: (await response.json()) as Ticket });
    } catch {
      setLoad({ kind: "error" });
    }
  }, [sesionId, participanteId, fetchCobro]);

  useEffect(() => {
    if (!demo) void fetchTicket();
  }, [demo, fetchTicket]);

  // Any live event of this table may mean "paid": ask the server, which is the one that knows.
  useEffect(() => {
    if (last && !demo) void fetchTicket();
  }, [last, demo, fetchTicket]);

  async function requestReissue() {
    if (!participanteId) {
      setNotReceived(true);
      return;
    }
    if (reissue.kind === "pending" || reissue.kind === "ready") return;

    setReissue({ kind: "pending" });
    try {
      const response = await api<ReissueResponse>(`/sesiones/${sesionId}/cobros/${participanteId}/qr`, { method: "POST" });
      setReissue(response.qr_modules?.length ? { kind: "ready", response } : { kind: "error" });
    } catch {
      setReissue({ kind: "error" });
    }
  }

  /** The same share becomes a hosted card link (Apple Pay / Google Pay): POST /sesiones/{id}/cobros/{p}/link. */
  async function chooseCard() {
    if (!participanteId || card.kind === "pending" || card.kind === "ready") return;
    setCard({ kind: "pending" });
    try {
      const response = await api<{ link_url: string }>(`/sesiones/${sesionId}/cobros/${participanteId}/link`, { method: "POST" });
      setCard(response.link_url ? { kind: "ready", url: response.link_url } : { kind: "error" });
    } catch {
      setCard({ kind: "error" });
    }
  }

  if (load.kind === "loading") {
    return (
      <PageLayout recipe="detail" header={<PageHeader title="Tu pago" />}>
        <p role="status" className="text-text-2">
          Cargando…
        </p>
      </PageLayout>
    );
  }

  if (load.kind === "error") {
    return (
      <PageLayout recipe="detail" header={<PageHeader title="Tu pago" />}>
        <Surface>
          <p role="alert">No pudimos cargar tu ticket. Revisa tu conexión e intenta de nuevo.</p>
          <div className="mt-4">
            <Button onClick={() => void fetchTicket()}>Reintentar</Button>
          </div>
        </Surface>
      </PageLayout>
    );
  }

  if (load.kind === "waiting" && reissue.kind === "ready") {
    const { cobro: replacement, qr_modules: modules, demo_data: reissueDemo } = reissue.response;

    return (
      <PageLayout recipe="flow" header={<PageHeader title="Tu pago" subtitle={cobro?.negocio ?? negocio} />}>
        <Surface className="flex flex-col items-center gap-3 text-center">
          <h2 className="text-xl font-semibold">Escanea para pagar con CoDi</h2>
          <p className="tnum text-2xl font-semibold">{pesos(replacement.monto)}</p>
          {modules && <CoDiQR modules={modules} />}
          {reissueDemo ? <DemoBadge /> : <p className="text-text-2">Abre la app de tu banco para escanear el código.</p>}
          <p role="status" className="text-sm text-text-2">Notificación reemplazada</p>
        </Surface>
      </PageLayout>
    );
  }

  if (load.kind === "waiting") {
    const amount = cobro?.monto_cents ?? monto;
    const shop = cobro?.negocio ?? negocio;
    const method = cobro?.metodo ?? metodo;
    const qr = qrUrl ?? cobro?.qr_url ?? undefined;
    const link = (card.kind === "ready" ? card.url : undefined) ?? linkUrl ?? cobro?.link_url ?? undefined;
    const expired = cobro !== null && DEAD_PUSH.includes(cobro.estado);
    const replaced = cobro?.estado === "CANCELADO";
    const showFallback = method === "codi_qr" || method === "link" || notReceived || card.kind === "ready";
    const hero = expired
      ? "Tu notificación venció. Paga con tarjeta, Apple Pay o Google Pay."
      : replaced
        ? "Este cobro fue reemplazado por uno nuevo."
        : amount !== undefined
        ? `Revisa tu app del banco: cobro de ${pesos(amount)} de ${shop ?? "el negocio"}`
        : "Revisa tu app del banco para aprobar el cobro";
    return (
      <PageLayout
        recipe="map"
        header={<PageHeader title="Tu pago" />}
        stage={
          <Surface className="flex h-full min-h-[520px] flex-col justify-center">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="inline-flex items-center gap-2">
                <span aria-hidden className="size-2.5 rounded-full bg-accent motion-safe:animate-pulse" />
                {replaced || expired ? (
                  <Chip tone="warn" size="sm">
                    {replaced ? "Cobro reemplazado" : "Notificación vencida"}
                  </Chip>
                ) : (
                  <Chip tone="accent" size="sm">
                    Esperando confirmación
                  </Chip>
                )}
              </span>
              {(demo || cobro?.demo_data) && <DemoBadge />}
            </div>
            <h2 className="mt-5 text-xl font-semibold leading-[1.1] tracking-tight sm:text-2xl">{hero}</h2>
            <p className="mt-3 text-text-2" role="status">
              Esta pantalla se convierte en tu ticket al pagar.
            </p>
            {replaced && (
              <div className="mt-4">
                <Button size="sm" onClick={() => void fetchCobro()}>
                  Ver cobro vigente
                </Button>
              </div>
            )}
            {!replaced && card.kind !== "ready" && !!participanteId && (
              <div className="mt-4 flex flex-col items-start gap-2">
                <Button
                  variant={expired ? "primary" : "secondary"}
                  className="h-auto min-h-12 py-2.5 text-center"
                  onClick={() => void chooseCard()}
                  disabled={card.kind === "pending"}
                >
                  {card.kind === "pending"
                    ? "Preparando enlace…"
                    : expired
                      ? "Pagar con tarjeta / Apple Pay / Google Pay"
                      : "Prefiero pagar con tarjeta"}
                </Button>
                {card.kind === "error" && (
                  <p role="alert" className="text-sm text-bad">
                    No pudimos preparar el enlace. Pídele al mesero que te ayude.
                  </p>
                )}
              </div>
            )}
            {showFallback && (
              <div className="mt-6 flex flex-col-reverse gap-4 border-t border-line pt-5 sm:flex-row sm:items-center">
                {(qr || qrDemo) && (
                  <figure className="flex shrink-0 flex-col items-start gap-2">
                    {qr ? (
                      <img src={qr} alt="Código QR de CoDi" className="size-28 rounded-lg bg-white p-1.5" />
                    ) : (
                      <SampleQR />
                    )}
                    {qrDemo && (
                      <span className="flex items-center gap-2 text-xs text-text-2">
                        <DemoBadge size="sm" />
                        Código de muestra
                      </span>
                    )}
                  </figure>
                )}
                <div className="flex min-w-0 flex-col gap-3">
                  <SectionHeader title={
                      card.kind === "ready"
                        ? "Paga con tarjeta"
                        : qr || link || qrDemo
                        ? "O paga con CoDi"
                        : method === "codi_qr" || method === "link"
                          ? "Código no disponible"
                          : "No te llegó el cobro"
                    } />
                  {qr || link ? (
                    <>
                      <p className="text-sm text-text-2">Escanea el código con tu app del banco o usa el enlace.</p>
                      <div className="flex flex-wrap gap-2">
                        {link && (
                          <a
                            className="inline-flex h-10 items-center rounded-full bg-accent px-4 text-sm font-medium text-accent-ink"
                            href={link}
                            rel="noreferrer"
                          >
                            Abrir enlace de pago
                          </a>
                        )}
                        {link && <CopyLinkButton url={link} />}
                      </div>
                    </>
                  ) : (
                    <>
                      <p role="status" className="text-sm text-text-2">
                        {method === "codi_qr" || method === "link"
                          ? "El código aún no está listo. Pídele al mesero que te muestre el código de pago."
                          : "Tu app no recibió la notificación. Pídele al mesero que te reenvíe el cobro."}
                      </p>
                      <div className="flex flex-wrap gap-2">
                        <Button size="sm" onClick={() => void fetchTicket()}>
                          Reintentar
                        </Button>
                      </div>
                    </>
                  )}
                </div>
              </div>
            )}
            {!showFallback && !expired && !replaced && (
              <div className="mt-4">
                {reissue.kind === "error" ? (
                  <div className="flex flex-col items-start gap-3">
                    <p role="alert" className="text-bad">
                      No pudimos generar el código CoDi. Avisa al mesero.
                      {" "}Pídele al mesero que te reenvíe el cobro.
                    </p>
                    <Button onClick={() => void requestReissue()}>Reintentar</Button>
                  </div>
                ) : (
                  <Button onClick={() => void requestReissue()} disabled={reissue.kind === "pending"}>
                    {reissue.kind === "pending" ? "Generando código…" : "No me llegó"}
                  </Button>
                )}
              </div>
            )}
          </Surface>
        }
        panel={<BankNotification negocio={shop} />}
      />
    );
  }

  const t = load.ticket;
  // The customer's own share (from the server) when known; the whole table otherwise.
  const mine = t.mi_parte?.monto_cents ?? monto;
  const paid = mine ?? t.total_cents;
  return (
    <PageLayout
      recipe="flow"
      header={
        <div className="flex items-center justify-between gap-3">
          <PageHeader title="Tu ticket" subtitle={`${t.negocio} · ${t.lugar}`} />
          {demo && <DemoBadge />}
        </div>
      }
    >
      <Surface>
        <div className="flex items-end justify-between gap-3">
          <div className="flex flex-col gap-1">
            <span className="tnum text-2xl font-semibold leading-none text-ok">{pesos(paid)}</span>
            <span className="text-sm text-text-2">{mine !== undefined ? "Tu parte, pagada" : "Total pagado"}</span>
            {mine !== undefined && (
              <span className="mt-1 flex items-baseline gap-2 text-sm text-text-2">
                <span>Total de la mesa</span>
                <span className="tnum">{pesos(t.total_cents)}</span>
              </span>
            )}
          </div>
          <Chip tone="ok" size="sm">
            Pagado · CoDi
          </Chip>
        </div>
        {t.lineas.length === 0 ? (
          <p className="mt-5 text-text-2">Esta cuenta no tiene consumos registrados.</p>
        ) : (
          <ul className="mt-5 divide-y divide-line border-y border-line">
            {t.lineas.map((l) => (
              <li key={l.producto_id} className="flex items-baseline justify-between gap-3 py-3">
                <span>
                  <span className="tnum mr-2 text-text-2">{l.cantidad}×</span>
                  <span>{l.nombre}</span>
                </span>
                <span className="tnum">{pesos(l.subtotal_cents)}</span>
              </li>
            ))}
          </ul>
        )}
        <dl className="mt-4 flex flex-col gap-1.5">
          <div className="flex justify-between">
            <dt className="text-text-2">Subtotal</dt>
            <dd className="tnum">{pesos(t.subtotal_cents)}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-text-2">Propina</dt>
            <dd className="tnum">{pesos(t.propina_cents)}</dd>
          </div>
          <div className="flex justify-between font-semibold">
            <dt>Total</dt>
            <dd className="tnum">{pesos(t.total_cents)}</dd>
          </div>
        </dl>
        {t.referencias.length > 0 && (
          <p className="mt-4 text-sm text-text-2">
            Folio CoDi:{" "}
            {t.referencias.map((r) => (
              <span key={r} className="tnum mr-2 font-semibold text-text">
                {folio(r)}
              </span>
            ))}
          </p>
        )}
        <p className="mt-3 text-xs text-text-2">Precios congelados al pedir.</p>
      </Surface>
    </PageLayout>
  );
}
