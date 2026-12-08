import { useCallback, useEffect, useState, type FormEvent } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, DemoBadge, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Linea = { producto_id: number; nombre: string; cantidad: number; precio_unitario_cents: number; subtotal_cents: number };
type Cuenta = { lineas: Linea[]; subtotal_cents: number };
type Mesa = {
  negocio: string;
  lugar: string;
  sesion_id: number | null;
  estado: string | null;
  participante_id: number | null;
  demo_data: boolean;
  cuenta: Cuenta | null;
  cobro?: Cobro | null;
};
type Cobro = { monto_cents: number; estado: string; metodo: string };

/** Customer table page (locked screen 3, recipe detail): scan, consent, simulated OTP, then the live bill. */
export function MesaPage({ params }: { params: Record<string, string> }) {
  const token = params.token;
  const [mesa, setMesa] = useState<Mesa | null>(null);
  const [error, setError] = useState<"invalido" | "red" | null>(null);

  const load = useCallback(() => {
    api<Mesa>(`/l/${encodeURIComponent(token)}`)
      .then((m) => {
        setMesa(m);
        setError(null);
      })
      .catch((e: Error) => setError(e.message.startsWith("404") ? "invalido" : "red"));
  }, [token]);

  useEffect(load, [load]);

  const joined = mesa?.participante_id != null;
  const { last } = useRealtime(joined && mesa?.sesion_id ? `sesion:${mesa.sesion_id}` : null);
  useEffect(() => {
    if (last) load(); // any event on sesion:{id} means the bill changed: refetch the snapshot
  }, [last, load]);

  if (error === "invalido")
    return (
      <PageLayout recipe="detail" header={<h1 className="text-xl font-semibold">Letrero no válido</h1>}>
        <Surface>
          <p>Este letrero ya no es válido. Pide al mesero que te dé uno nuevo.</p>
        </Surface>
      </PageLayout>
    );
  if (error === "red")
    return (
      <PageLayout recipe="detail" header={<h1 className="text-xl font-semibold">Sin conexión</h1>}>
        <Surface>
          <p className="mb-4">No pudimos cargar tu mesa.</p>
          <Button variant="primary" onClick={load}>
            Reintentar
          </Button>
        </Surface>
      </PageLayout>
    );
  if (!mesa)
    return (
      <PageLayout recipe="detail" header={<h1 className="text-xl font-semibold">Abriendo tu mesa…</h1>}>
        <Surface>
          <p className="text-text-2" role="status">
            Cargando…
          </p>
        </Surface>
      </PageLayout>
    );

  return (
    <PageLayout
      recipe="detail"
      header={
        <div className="flex items-center justify-between gap-3">
          <h1 className="text-lg font-semibold leading-tight">
            Estás en la {mesa.lugar} de {mesa.negocio}
          </h1>
          {mesa.demo_data && <DemoBadge />}
        </div>
      }
    >
      {joined ? <Joined mesa={mesa} /> : <JoinForm token={token} onJoined={setMesa} />}
    </PageLayout>
  );
}

function JoinForm({ token, onJoined }: { token: string; onJoined: (m: Mesa) => void }) {
  const [telefono, setTelefono] = useState("");
  const [codigo, setCodigo] = useState("");
  const [consent, setConsent] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setMsg(null);
    try {
      onJoined(
        await api<Mesa>("/auth/otp/verificar", {
          method: "POST",
          body: JSON.stringify({ qr_token: token, telefono, codigo, consentimiento: consent }),
        }),
      );
    } catch {
      setMsg("Revisa tu número y el código e inténtalo de nuevo.");
    } finally {
      setBusy(false);
    }
  }

  const field = "h-12 w-full rounded-[var(--radius-md)] border border-line bg-surface px-4 text-base";
  return (
    <Surface>
      <SectionHeader title="Entra a la mesa" />
      <form onSubmit={submit} className="mt-4 flex flex-col gap-4">
        <label className="flex flex-col gap-1 text-sm text-text-2">
          Tu celular
          <input className={field} inputMode="tel" autoComplete="tel" placeholder="55 1234 5678" value={telefono} onChange={(e) => setTelefono(e.target.value)} />
        </label>
        <div className="flex flex-col gap-1 text-sm text-text-2">
          <label className="flex flex-col gap-1">
            Código de verificación
            <input className={field} inputMode="numeric" autoComplete="one-time-code" value={codigo} onChange={(e) => setCodigo(e.target.value)} />
          </label>
          <span className="text-xs">Demostración: el código se simula, usa 123456.</span>
        </div>
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" className="mt-1" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
          <span>
            Acepto el aviso de privacidad: usarán mi número solo para esta cuenta y su cobro por CoDi.
          </span>
        </label>
        {msg && (
          <p role="alert" className="text-sm text-bad">
            {msg}
          </p>
        )}
        <Button type="submit" variant="primary" disabled={busy || !consent || !telefono || !codigo}>
          Entrar a la mesa
        </Button>
      </form>
    </Surface>
  );
}

function Bill({ cuenta }: { cuenta: Cuenta | null }) {
  const lineas = cuenta?.lineas ?? [];
  return (
    <Surface>
      <div className="flex flex-wrap items-end justify-between gap-x-3 gap-y-2">
        <div className="flex min-w-0 flex-col gap-1">
          <span data-testid="total" className="tnum text-2xl font-semibold leading-none">
            {pesos(cuenta?.subtotal_cents ?? 0)}
          </span>
          <span className="text-sm text-text-2">Tu cuenta, en vivo</span>
        </div>
        <Chip tone="accent" size="sm">
          Número confirmado
        </Chip>
      </div>
      {lineas.length === 0 ? (
        <div className="mt-6 flex min-h-32 flex-col justify-center gap-1 border-y border-line py-6">
          <p className="font-semibold">Todavía no hay pedidos.</p>
          <p className="text-text-2">Pídele al mesero por WhatsApp o en la mesa: lo que apunte aparece aquí al instante.</p>
        </div>
      ) : (
        <ul className="mt-5 divide-y divide-line border-y border-line">
          {lineas.map((l) => (
            <li key={l.producto_id} className="flex items-baseline justify-between gap-3 py-3">
              <span>
                <span className="tnum mr-2 text-text-2">{l.cantidad}×</span>
                {l.nombre}
              </span>
              <span className="tnum">{pesos(l.subtotal_cents)}</span>
            </li>
          ))}
        </ul>
      )}
      <p className="mt-3 text-xs text-text-2">Precios congelados al pedir.</p>
    </Surface>
  );
}

type Vista = "cuenta" | "dividir" | "menu" | "pagar";
const VISTAS: { id: Vista; label: string }[] = [
  { id: "cuenta", label: "Cuenta" },
  { id: "dividir", label: "Dividir" },
  { id: "menu", label: "Menú" },
  { id: "pagar", label: "Pagar" },
];

/** After joining: the live bill plus the split, menu and pay entries the table page promises. */
function Joined({ mesa }: { mesa: Mesa }) {
  const [vista, setVista] = useState<Vista>("cuenta");
  const total = mesa.cuenta?.subtotal_cents ?? 0;
  return (
    <div className="flex flex-col gap-4">
      <div role="tablist" aria-label="Tu mesa" className="grid grid-cols-4 gap-1 rounded-[var(--radius-md)] border border-line bg-surface p-1">
        {VISTAS.map((v) => (
          <button
            key={v.id}
            role="tab"
            type="button"
            aria-selected={vista === v.id}
            onClick={() => setVista(v.id)}
            className={`h-11 rounded-[var(--radius-sm)] text-sm font-semibold ${vista === v.id ? "bg-accent text-accent-ink" : "text-text-2"}`}
          >
            {v.label}
          </button>
        ))}
      </div>
      {vista === "cuenta" && <Bill cuenta={mesa.cuenta} />}
      {vista === "dividir" && <Dividir total={total} />}
      {vista === "menu" && <Menu sesionId={mesa.sesion_id} />}
      {vista === "pagar" && <Pagar total={total} cobro={mesa.cobro ?? null} />}
    </div>
  );
}

function Dividir({ total }: { total: number }) {
  const [personas, setPersonas] = useState(2);
  const base = Math.floor(total / personas);
  const resto = total - base * personas;
  return (
    <Surface>
      <SectionHeader title="Dividir en partes iguales" />
      <div className="mt-4 flex items-center justify-between gap-3">
        <span className="text-text-2">Personas</span>
        <div className="flex items-center gap-3">
          <Button variant="secondary" aria-label="Menos personas" disabled={personas <= 2} onClick={() => setPersonas(personas - 1)}>
            −
          </Button>
          <span data-testid="personas" className="tnum w-8 text-center text-lg font-semibold">
            {personas}
          </span>
          <Button variant="secondary" aria-label="Más personas" disabled={personas >= 12} onClick={() => setPersonas(personas + 1)}>
            +
          </Button>
        </div>
      </div>
      <p className="mt-6 text-text-2">Cada quien paga</p>
      <p data-testid="parte" className="tnum text-xl font-semibold">
        {pesos(base)}
      </p>
      {resto > 0 && (
        <p data-testid="resto" className="mt-1 text-sm text-text-2">
          {resto === 1 ? "Una persona paga" : `${resto} personas pagan`} {pesos(base + 1)} para cubrir los centavos sobrantes.
        </p>
      )}
      <p className="mt-3 text-xs text-text-2">Cálculo de referencia sobre {pesos(total)}.</p>
    </Surface>
  );
}

type Producto = { id: number; nombre: string; precio_base: number };

function Menu({ sesionId }: { sesionId: number | null }) {
  const [items, setItems] = useState<Producto[] | null>(null);
  const [fallo, setFallo] = useState(false);
  useEffect(() => {
    if (sesionId == null) return;
    api<{ productos: Producto[] }>(`/sesiones/${sesionId}/catalogo`)
      .then((c) => setItems(c.productos))
      .catch(() => setFallo(true));
  }, [sesionId]);
  return (
    <Surface>
      <SectionHeader title="Menú" />
      {fallo ? (
        <p role="alert" className="mt-4 text-sm text-bad">
          No pudimos cargar el menú. Pídelo al mesero.
        </p>
      ) : items === null ? (
        <p className="mt-4 text-text-2" role="status">
          Cargando…
        </p>
      ) : items.length === 0 ? (
        <p className="mt-4 text-text-2">Todavía no hay productos publicados.</p>
      ) : (
        <ul className="mt-4 divide-y divide-line border-y border-line">
          {items.map((p) => (
            <li key={p.id} className="flex items-baseline justify-between gap-3 py-3">
              <span>{p.nombre}</span>
              <span className="tnum">{pesos(p.precio_base)}</span>
            </li>
          ))}
        </ul>
      )}
    </Surface>
  );
}

const ESTADO_COBRO: Record<string, string> = {
  PAGADO: "Pagado. ¡Gracias!",
  FALLIDO: "No se pudo cobrar. Avisa al mesero para reintentar.",
  RECHAZADO: "El banco rechazó el pago. Avisa al mesero para reintentar.",
  ERROR: "No se pudo cobrar. Avisa al mesero para reintentar.",
  EXPIRADO: "El cobro expiró. Avisa al mesero para generar otro.",
  CANCELADO: "El cobro se canceló. Avisa al mesero si aún quieres pagar.",
};

const COBRO_ABIERTO = ["CREADO", "ENVIADO", "PENDIENTE"];

function textoCobro(cobro: Cobro): string {
  if (COBRO_ABIERTO.includes(cobro.estado)) {
    if (cobro.metodo === "codi_push") return "Enviado a tu celular: apruébalo en tu app del banco.";
    return "Pídele al mesero tu código QR, enlace de pago o cobro en efectivo: aquí verás cuando quede pagado.";
  }
  return ESTADO_COBRO[cobro.estado] ?? `Estado del cobro: ${cobro.estado}.`;
}

function Pagar({ total, cobro }: { total: number; cobro: Cobro | null }) {
  return (
    <Surface>
      <SectionHeader title="Pagar con CoDi" />
      {cobro ? (
        <>
          <p className="mt-4 text-text-2">Tu cobro</p>
          <p data-testid="cobro" className="tnum text-xl font-semibold">
            {pesos(cobro.monto_cents)}
          </p>
          <p className="mt-4">{textoCobro(cobro)}</p>
        </>
      ) : (
        <>
          <p className="mt-4 text-text-2">Total de tu cuenta</p>
          <p className="tnum text-xl font-semibold">{pesos(total)}</p>
          <p className="mt-4">Pide la cuenta al mesero: te llega el cobro por CoDi a tu celular y aquí verás cuando quede pagada.</p>
        </>
      )}
    </Surface>
  );
}
