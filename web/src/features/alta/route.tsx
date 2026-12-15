import { useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, Surface } from "../../lib/ui/kit";
import type { FeatureRoute } from "../../lib/ui/router";
import { PageHeader, PageLayout } from "../../lib/ui/shell";

const PASOS = ["Giro", "pey", "Catálogo", "Plano", "Letreros", "Personal", "Calibración", "Preferencias"] as const;
const GIROS = ["restaurante", "bar", "barbería", "taller", "hotel", "consultorio", "mostrador", "eventos"];
const CLAVE = "alta:v1";

type Progreso = { negocioId: number | null; paso: number };
type PeyVista = { api_key_ultimos4: string | null; webhook_secret_ultimos4: string | null; webhook_url: string };

function leer(): Progreso {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE) ?? "null") as Progreso | null;
    if (guardado && Number.isInteger(guardado.paso) && guardado.paso >= 0 && guardado.paso < PASOS.length) return guardado;
  } catch {
    // corrupt storage: start over
  }
  return { negocioId: null, paso: 0 };
}

const inputCls = "mt-1 w-full rounded-xl border border-line bg-surface px-3 py-2 text-base";

function Campo({ etiqueta, children }: { etiqueta: string; children: React.ReactNode }) {
  return (
    <label className="block text-sm text-text-2">
      {etiqueta}
      {children}
    </label>
  );
}

function PasoGiro({ alCrear }: { alCrear: (id: number) => void }) {
  const [nombre, setNombre] = useState("");
  const [giro, setGiro] = useState("");
  const [dueno, setDueno] = useState("");
  const [telefono, setTelefono] = useState("");
  const [pin, setPin] = useState("");
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const completo = nombre && giro && dueno && telefono && pin;

  async function crear() {
    setCargando(true);
    setError("");
    try {
      const r = await api<{ negocio_id: number }>("/negocios", {
        method: "POST",
        body: JSON.stringify({ nombre, giro, nombre_dueno: dueno, telefono, pin }),
      });
      alCrear(r.negocio_id);
    } catch {
      setError("No pudimos crear el negocio. Revisa los datos (el teléfono quizá ya está registrado) e intenta de nuevo.");
    } finally {
      setCargando(false);
    }
  }

  return (
    <Surface>
      <h2 className="text-lg font-semibold">Cuéntanos de tu negocio</h2>
      <div className="mt-3 flex flex-col gap-3">
        <Campo etiqueta="Nombre del negocio">
          <input className={inputCls} value={nombre} onChange={(e) => setNombre(e.target.value)} />
        </Campo>
        <div>
          <p className="text-sm text-text-2">Giro</p>
          <div className="mt-1 flex flex-wrap gap-2">
            {GIROS.map((g) => (
              <Button key={g} size="sm" variant={giro === g ? "primary" : "secondary"} aria-pressed={giro === g} onClick={() => setGiro(g)}>
                {g}
              </Button>
            ))}
          </div>
        </div>
        <Campo etiqueta="Tu nombre">
          <input className={inputCls} value={dueno} onChange={(e) => setDueno(e.target.value)} />
        </Campo>
        <Campo etiqueta="Teléfono">
          <input className={inputCls} inputMode="tel" value={telefono} onChange={(e) => setTelefono(e.target.value)} />
        </Campo>
        <Campo etiqueta="PIN">
          <input className={inputCls} type="password" inputMode="numeric" value={pin} onChange={(e) => setPin(e.target.value)} />
        </Campo>
        {error && <p role="alert" className="text-sm text-bad">{error}</p>}
        <Button variant="primary" disabled={!completo || cargando} onClick={crear}>
          {cargando ? "Creando…" : "Crear negocio"}
        </Button>
      </div>
    </Surface>
  );
}

function PasoPey({ negocioId, alGuardar }: { negocioId: number; alGuardar: () => void }) {
  const [llave, setLlave] = useState("");
  const [secreto, setSecreto] = useState("");
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const [vista, setVista] = useState<PeyVista>();

  async function guardar() {
    setCargando(true);
    setError("");
    try {
      const v = await api<PeyVista>("/negocio/pey", {
        method: "PUT",
        body: JSON.stringify({ negocio_id: negocioId, api_key: llave, webhook_secret: secreto }),
      });
      setLlave("");
      setSecreto("");
      setVista(v);
    } catch {
      setError("No pudimos guardar la conexión. Revisa la llave y vuelve a intentar.");
    } finally {
      setCargando(false);
    }
  }

  return (
    <Surface>
      <h2 className="text-lg font-semibold">Conecta pey</h2>
      {vista ? (
        <div className="mt-3 flex flex-col gap-3">
          <Chip tone="ok">Conectado</Chip>
          <p className="text-sm">Llave guardada: ••••{vista.api_key_ultimos4}</p>
          <p className="text-sm">Registra esta URL de webhook en pey:</p>
          <code className="break-all rounded-xl bg-surface-2 p-3 text-sm">{vista.webhook_url}</code>
          <Button variant="primary" onClick={alGuardar}>Continuar</Button>
        </div>
      ) : (
        <div className="mt-3 flex flex-col gap-3">
          <Campo etiqueta="Llave de pey">
            <input className={inputCls} type="password" autoComplete="off" value={llave} onChange={(e) => setLlave(e.target.value)} />
          </Campo>
          <Campo etiqueta="Secreto del webhook">
            <input className={inputCls} type="password" autoComplete="off" value={secreto} onChange={(e) => setSecreto(e.target.value)} />
          </Campo>
          {error && <p role="alert" className="text-sm text-bad">{error}</p>}
          <Button variant="primary" disabled={llave.length < 8 || secreto.length < 8 || cargando} onClick={guardar}>
            {cargando ? "Guardando…" : "Guardar"}
          </Button>
        </div>
      )}
    </Surface>
  );
}

const ENLACES: Record<number, { texto: string; href: string; accion: string }> = {
  2: { texto: "Sube tus productos y precios.", href: "/catalogo", accion: "Abrir catálogo" },
  3: { texto: "Dibuja tus mesas o lugares en el plano.", href: "/negocio", accion: "Abrir plano" },
  4: { texto: "Descarga los letreros con QR para cada lugar.", href: "/api/negocio/letreros.pdf", accion: "Descargar PDF de letreros" },
  5: { texto: "Da de alta a tu equipo con su PIN.", href: "/personal", accion: "Abrir personal" },
  6: { texto: "Ajusta la brújula con unas cuentas de prueba.", href: "/brujula", accion: "Abrir calibración" },
  7: { texto: "Propina, alertas, WiFi y mensaje de bienvenida.", href: "/preferencias", accion: "Abrir preferencias" },
};

function PasoEnlace({ paso, ultimo, alAvanzar }: { paso: number; ultimo: boolean; alAvanzar: () => void }) {
  const e = ENLACES[paso];
  return (
    <Surface>
      <h2 className="text-lg font-semibold">{PASOS[paso]}</h2>
      <p className="mt-2 text-sm text-text-2">{e.texto}</p>
      {paso === 4 && (
        <div className="mt-4 flex flex-wrap gap-3" aria-label="Vista previa de letreros">
          {["Mesa 1", "Mesa 2"].map((lugar) => (
            <div key={lugar} className="flex w-40 flex-col items-center gap-2 rounded-2xl border border-line bg-surface-2 p-4 text-center">
              <div className="flex h-24 w-24 items-center justify-center rounded-xl border border-dashed border-line text-sm text-text-2">QR</div>
              <p className="text-base font-semibold">{lugar}</p>
              <p className="text-xs text-text-2">Escanea y paga</p>
            </div>
          ))}
          <p className="w-full text-xs text-text-2">Vista previa. El PDF trae un QR por cada lugar de tu plano.</p>
        </div>
      )}
      <div className="mt-3 flex flex-wrap gap-2">
        <a href={e.href}>
          <Button variant="secondary">{e.accion}</Button>
        </a>
        <Button variant="primary" onClick={alAvanzar}>{ultimo ? "Terminar" : "Listo, siguiente"}</Button>
      </div>
    </Surface>
  );
}

function Alta() {
  const [progreso, setProgreso] = useState<Progreso>(leer);
  const { negocioId, paso } = progreso;

  function ir(nuevo: Progreso) {
    localStorage.setItem(CLAVE, JSON.stringify(nuevo));
    setProgreso(nuevo);
  }

  const terminado = paso >= PASOS.length;
  return (
    <PageLayout
      recipe="flow"
      header={<PageHeader title="Abre tu negocio" subtitle="Unos 20 minutos, paso a paso. Tu avance se guarda." />}
    >
      <div className="flex flex-col gap-2">
        <p className="text-sm font-medium">
          {terminado ? "Completaste los 8 pasos" : `Paso ${paso + 1} de ${PASOS.length} · ${PASOS[paso]}`}
        </p>
        <ol className="grid grid-cols-8 gap-1" aria-label="Pasos">
          {PASOS.map((nombre, i) => (
            <li
              key={nombre}
              aria-current={i === paso ? "step" : undefined}
              className={`h-2 rounded-full ${i < paso ? "bg-ok" : i === paso ? "bg-accent" : "bg-line"}`}
            >
              <span className="sr-only">{`${i + 1}. ${nombre}`}</span>
            </li>
          ))}
        </ol>
      </div>
      {terminado ? (
        <Surface>
          <h2 className="text-lg font-semibold">Todo listo</h2>
          <a href="/negocio"><Button variant="primary">Ir a mi negocio</Button></a>
        </Surface>
      ) : paso === 0 || negocioId === null ? (
        <PasoGiro alCrear={(id) => ir({ negocioId: id, paso: 1 })} />
      ) : paso === 1 ? (
        <PasoPey negocioId={negocioId} alGuardar={() => ir({ negocioId, paso: 2 })} />
      ) : (
        <PasoEnlace paso={paso} ultimo={paso === PASOS.length - 1} alAvanzar={() => ir({ negocioId, paso: paso + 1 })} />
      )}
    </PageLayout>
  );
}

export const route: FeatureRoute = { path: "/alta", shell: "owner", Component: Alta };
