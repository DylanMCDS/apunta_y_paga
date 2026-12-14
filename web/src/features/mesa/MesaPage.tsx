import { CheckCircle } from "@phosphor-icons/react";
import { useCallback, useEffect, useState, type FormEvent } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";
import { Button, Chip, DemoBadge, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";
import { mesaActions, mesaTabs, type MesaCtx, type MesaTab } from "../../lib/ui/slots";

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
  nombre?: string | null;
};
type Cobro = { monto_cents: number; estado: string; metodo: string };

/** Customer table page (locked screen 3, recipe detail): scan, consent, simulated OTP, then the live bill. */
export function MesaPage({ params }: { params: Record<string, string> }) {
  const token = params.token;
  const [mesa, setMesa] = useState<Mesa | null>(null);
  const [error, setError] = useState<"invalido" | "red" | null>(null);
  const [aviso, setAviso] = useState<string | null>(null);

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
  const { last } = useRealtime(joined && mesa?.sesion_id ? `sesion/${mesa.sesion_id}` : null);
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
      {joined ? (
        <>
          {mesa.nombre && (
            <p className="flex items-center gap-2 text-base font-semibold">
              Hola {mesa.nombre}, ya estás en la {mesa.lugar}
              <CheckCircle size={20} weight="fill" aria-label="Verificado" />
            </p>
          )}
          <Joined mesa={mesa} />
          <ForgetMe onForgotten={(m) => {
              setAviso(m);
              setMesa({ ...mesa, participante_id: null, nombre: null });
            }}
          />
        </>
      ) : (
        <>
          {aviso && (
            <p role="status" className="text-sm text-text-2">
              {aviso}
            </p>
          )}
          <JoinForm token={token} lugar={mesa.lugar} onJoined={setMesa} />
        </>
      )}
    </PageLayout>
  );
}

/** ARCO (IDEA.md §16.4): the customer erases their number, nickname and history; paid tickets stay. */
function ForgetMe({ onForgotten }: { onForgotten: (mensaje: string) => void }) {
  const [aviso, setAviso] = useState<string | null>(null);
  async function borrar() {
    try {
      const r = await api<{ mensaje: string }>("/clientes/yo", { method: "DELETE" });
      onForgotten(r.mensaje);
    } catch {
      setAviso("No pudimos borrar tus datos. Inténtalo de nuevo.");
    }
  }
  return (
    <div className="flex flex-col gap-2">
      <Button variant="ghost" onClick={borrar}>
        Borrar mis datos
      </Button>
      {aviso && (
        <p role="status" className="text-sm text-text-2">
          {aviso}
        </p>
      )}
    </div>
  );
}

function JoinForm({ token, lugar, onJoined }: { token: string; lugar: string; onJoined: (m: Mesa) => void }) {
  const [nickname, setNickname] = useState("");
  const [telefono, setTelefono] = useState("");
  const [codigo, setCodigo] = useState("");
  const [consent, setConsent] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function enter(payload: Record<string, unknown>, fail: string) {
    setBusy(true);
    setMsg(null);
    try {
      onJoined(await api<Mesa>("/auth/otp/verificar", { method: "POST", body: JSON.stringify({ qr_token: token, consentimiento: true, ...payload }) }));
    } catch {
      setMsg(fail);
    } finally {
      setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void enter({ telefono, codigo, consentimiento: consent, nickname: nickname.trim() || null }, "Revisa tu número y el código e inténtalo de nuevo.");
  }

  const wa = `https://wa.me/?text=${encodeURIComponent(`Mesa ${lugar.replace(/\D/g, "") || lugar} · ${token}`)}`;

  const field = "h-12 w-full rounded-[var(--radius-md)] border border-line bg-surface px-4 text-base";
  return (
    <Surface>
      <SectionHeader title="Entra a la mesa" />
      <form onSubmit={submit} className="mt-4 flex flex-col gap-4">
        <label className="flex flex-col gap-1 text-sm text-text-2">
          Tu apodo (opcional)
          <input className={field} maxLength={40} autoComplete="nickname" placeholder="Ana" value={nickname} onChange={(e) => setNickname(e.target.value)} />
          <span className="text-xs">Lo ven el mesero y tus compañeros de mesa.</span>
        </label>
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
        <Button type="button" variant="ghost" disabled={busy} onClick={() => void enter({ consentimiento: consent }, "No te reconocemos aquí o falta tu consentimiento: acepta el aviso y verifica tu número.")}>
          Ya me verifiqué aquí antes
        </Button>
        <a className="text-center text-sm font-semibold underline" href={wa} target="_blank" rel="noreferrer">
          Verificar por WhatsApp
        </a>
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

/** After joining: the live bill, the menu, and every tab features add as mesaTab.tsx files (lib/ui/slots.ts). */
function Joined({ mesa }: { mesa: Mesa }) {
  const ctx: MesaCtx = {
    sesionId: mesa.sesion_id,
    participanteId: mesa.participante_id,
    total_cents: mesa.cuenta?.subtotal_cents ?? 0,
    cobro: mesa.cobro ?? null,
  };
  const built: (MesaTab & { order: number })[] = [
    { id: "cuenta", label: "Cuenta", order: 10, Component: () => null }, // drawn below from the snapshot
    { id: "menu", label: "Menú", order: 30, Component: () => null },
  ];
  const tabs = [...built, ...mesaTabs].sort((a, b) => (a.order ?? 100) - (b.order ?? 100));
  const [vista, setVista] = useState("cuenta");
  const actual = tabs.find((t) => t.id === vista) ?? tabs[0];
  return (
    <div className="flex flex-col gap-4">
      <div
        role="tablist"
        aria-label="Tu mesa"
        style={{ gridTemplateColumns: `repeat(${tabs.length}, 1fr)` }}
        className="grid gap-1 rounded-[var(--radius-md)] border border-line bg-surface p-1"
      >
        {tabs.map((t) => (
          <button
            key={t.id}
            role="tab"
            type="button"
            aria-selected={actual.id === t.id}
            onClick={() => setVista(t.id)}
            className={`h-11 rounded-[var(--radius-sm)] text-sm font-semibold ${actual.id === t.id ? "border-2 border-text bg-sunken text-text" : "border-2 border-transparent text-text-2"}`}
          >
            {t.label}
          </button>
        ))}
      </div>
      {actual.id === "cuenta" ? <Bill cuenta={mesa.cuenta} /> : actual.id === "menu" ? <Menu sesionId={mesa.sesion_id} /> : <actual.Component {...ctx} />}
      {mesaActions.map((a) => (
        <a.Component key={a.id} {...ctx} />
      ))}
    </div>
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

