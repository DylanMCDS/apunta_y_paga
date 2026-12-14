import { useCallback, useEffect, useState } from "react";

import { api } from "../../lib/api";
import { Button, Chip, PageHeader, PageLayout, SectionHeader, Surface, pesos } from "../../lib/ui";

type Producto = {
  id: number;
  nombre: string;
  precio_base: number;
  precio_a_confirmar: boolean;
  destacado_casa: boolean;
  etiquetas: string[];
  alergenos: string[];
  seccion_id: number | null;
  activo: boolean;
  disponible: boolean;
  /** Server-side price history when the admin list provides it. */
  historial_precio?: { anterior: number; nuevo: number }[];
};
type Seccion = { id: number | null; nombre: string };
type Panel = { id: number; kind: "precio" | "alergenos" };

const ALERGENOS: { valor: string; label: string }[] = [
  { valor: "gluten", label: "Gluten" },
  { valor: "lacteos", label: "Lácteos" },
  { valor: "huevo", label: "Huevo" },
  { valor: "cacahuate", label: "Cacahuate" },
  { valor: "frutos_secos", label: "Frutos secos" },
  { valor: "mariscos", label: "Mariscos" },
  { valor: "pescado", label: "Pescado" },
  { valor: "soya", label: "Soya" },
  { valor: "ajonjoli", label: "Ajonjolí" },
];
const FIELD = "h-11 w-full rounded-[var(--radius-sm)] border border-line bg-surface px-3 text-base";

/** Catalog admin (APY-083): the product list by section with a one-tap "Se acabó", price edits with history, declared allergens. */
export function CatalogoAdmin() {
  const [productos, setProductos] = useState<Producto[]>([]);
  const [secciones, setSecciones] = useState<Seccion[]>([]);
  const [negocioId, setNegocioId] = useState<number | null>(null);
  const [fallo, setFallo] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [panel, setPanel] = useState<Panel | null>(null);
  const [precio, setPrecio] = useState("");
  const [declarados, setDeclarados] = useState<string[]>([]);
  const [cambios, setCambios] = useState<Record<number, { anterior: number; nuevo: number }[]>>({});

  useEffect(() => {
    api<{ negocio_id: number }>("/negocio/mapa")
      .then((m) => setNegocioId(m.negocio_id))
      .catch(() => setFallo(true));
  }, []);

  useEffect(() => {
    if (negocioId == null) return;
    api<{ secciones: { id: number | null; nombre: string }[] }>(`/negocios/${negocioId}/menu`)
      .then((m) => setSecciones(m.secciones.map((s) => ({ id: s.id, nombre: s.nombre }))))
      .catch(() => {});
    api<Producto[]>(`/negocios/${negocioId}/productos`)
      .then((p) => setProductos(Array.isArray(p) ? p : []))
      .catch(() => setFallo(true));
  }, [negocioId]);

  const parche = useCallback((id: number, cambio: Partial<Producto>) => {
    setProductos((ps) => ps.map((p) => (p.id === id ? { ...p, ...cambio } : p)));
  }, []);

  const guardar = (id: number, ruta: string, method: "POST" | "PATCH", body: unknown, ok: () => void) => {
    setError(null);
    api(ruta, { method, body: JSON.stringify(body) })
      .then(ok)
      .catch(() => setError("No se pudo guardar. Intenta de nuevo."));
    return id;
  };

  const alternar = (p: Producto) =>
    guardar(p.id, `/productos/${p.id}/disponibilidad`, "POST", { disponible: !p.disponible }, () => parche(p.id, { disponible: !p.disponible }));

  const destacar = (p: Producto) =>
    guardar(p.id, `/productos/${p.id}`, "PATCH", { destacado_casa: !p.destacado_casa }, () => parche(p.id, { destacado_casa: !p.destacado_casa }));

  const confirmarPrecio = (p: Producto) =>
    guardar(p.id, `/productos/${p.id}`, "PATCH", { precio_a_confirmar: !p.precio_a_confirmar }, () => parche(p.id, { precio_a_confirmar: !p.precio_a_confirmar }));

  const abrirPrecio = (p: Producto) => {
    setPanel({ id: p.id, kind: "precio" });
    setPrecio((p.precio_base / 100).toFixed(2));
  };
  const abrirAlergenos = (p: Producto) => {
    setPanel({ id: p.id, kind: "alergenos" });
    setDeclarados(p.alergenos);
  };

  const guardarPrecio = (p: Producto) => {
    const nuevo = Math.round(Number(precio) * 100);
    if (!Number.isFinite(nuevo) || nuevo < 0 || precio.trim() === "") return setError("Escribe un precio válido.");
    guardar(p.id, `/productos/${p.id}`, "PATCH", { precio_base: nuevo }, () => {
      setCambios((c) => ({ ...c, [p.id]: [...(c[p.id] ?? []), { anterior: p.precio_base, nuevo }] }));
      parche(p.id, { precio_base: nuevo });
      setPanel(null);
    });
  };

  const guardarAlergenos = (p: Producto) =>
    // Only the declared list is written: confirmed tags are a different field and never inferred from it.
    guardar(p.id, `/productos/${p.id}`, "PATCH", { alergenos_declarados: declarados }, () => {
      parche(p.id, { alergenos: declarados });
      setPanel(null);
    });

  const grupos: { id: number | null; nombre: string; items: Producto[] }[] = [...secciones, { id: null, nombre: "Otros" }]
    .map((s) => ({ ...s, items: productos.filter((p) => (s.id === null ? !secciones.some((x) => x.id === p.seccion_id) : p.seccion_id === s.id)) }))
    .filter((g) => g.items.length > 0);

  return (
    <PageLayout recipe="flow" header={<PageHeader title="Catálogo" subtitle="Toca “Se acabó” y el cambio llega al instante a los meseros y a los clientes." />}>
      {fallo && (
        <Surface>
          <p>No pudimos cargar el catálogo.</p>
        </Surface>
      )}
      {error && (
        <p role="alert" className="text-sm">
          {error}
        </p>
      )}
      {grupos.map((g) => (
        <Surface key={g.nombre}>
          <SectionHeader title={g.nombre} />
          <ul className="mt-4 flex flex-col gap-5">
            {g.items.map((p) => {
              const historial = [...(p.historial_precio ?? []), ...(cambios[p.id] ?? [])];
              return (
                <li key={p.id} className="flex flex-col gap-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      <span className="font-semibold">{p.nombre}</span> <span className="tnum text-text-2">{pesos(p.precio_base)}</span>
                    </span>
                    <span className="flex flex-wrap gap-2">
                      {!p.disponible && <Chip>Agotado</Chip>}
                      {p.destacado_casa && <Chip tone="ok">Destacado</Chip>}
                      {p.precio_a_confirmar && <Chip>Precio a confirmar</Chip>}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant={p.disponible ? "secondary" : "primary"}
                      aria-label={`${p.disponible ? "Se acabó" : "Volver a ofrecer"}: ${p.nombre}`}
                      onClick={() => alternar(p)}
                    >
                      {p.disponible ? "Se acabó" : "Volver a ofrecer"}
                    </Button>
                    <Button size="sm" variant="ghost" aria-label={`Editar precio: ${p.nombre}`} onClick={() => abrirPrecio(p)}>
                      Editar precio
                    </Button>
                    <Button size="sm" variant="ghost" aria-label={`Alérgenos: ${p.nombre}`} onClick={() => abrirAlergenos(p)}>
                      Alérgenos
                    </Button>
                    <Button size="sm" variant="ghost" aria-label={`${p.destacado_casa ? "Quitar destacado" : "Destacar"}: ${p.nombre}`} onClick={() => destacar(p)}>
                      {p.destacado_casa ? "Quitar destacado" : "Destacar"}
                    </Button>
                    <Button size="sm" variant="ghost" aria-label={`Precio a confirmar: ${p.nombre}`} aria-pressed={p.precio_a_confirmar} onClick={() => confirmarPrecio(p)}>
                      Precio a confirmar
                    </Button>
                  </div>
                  {p.alergenos.length > 0 && <p className="text-sm text-text-2">Alérgenos declarados: {p.alergenos.join(", ")}</p>}
                  {panel?.id === p.id && panel.kind === "precio" && (
                    <div className="border-t border-line pt-3">
                      <label className="block text-sm text-text-2">
                        Precio de {p.nombre}
                        <input className={FIELD} inputMode="decimal" value={precio} onChange={(e) => setPrecio(e.target.value)} />
                      </label>
                      <div className="mt-2 flex gap-2">
                        <Button variant="primary" size="sm" onClick={() => guardarPrecio(p)}>
                          Guardar precio
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setPanel(null)}>
                          Cancelar
                        </Button>
                      </div>
                    </div>
                  )}
                  {panel?.id === p.id && panel.kind === "alergenos" && (
                    <div className="border-t border-line pt-3">
                      <p className="text-sm text-text-2">Declarados por el negocio, no verificados. Marca solo lo que sabes que contiene.</p>
                      <div className="mt-2 grid grid-cols-2 gap-2">
                        {ALERGENOS.map((a) => (
                          <label key={a.valor} className="flex items-center gap-2 text-base">
                            <input
                              type="checkbox"
                              className="accent-accent"
                              checked={declarados.includes(a.valor)}
                              onChange={(e) => setDeclarados((d) => (e.target.checked ? [...d, a.valor] : d.filter((x) => x !== a.valor)))}
                            />
                            {a.label}
                          </label>
                        ))}
                      </div>
                      <div className="mt-3 flex gap-2">
                        <Button variant="primary" size="sm" onClick={() => guardarAlergenos(p)}>
                          Guardar alérgenos
                        </Button>
                        <Button variant="ghost" size="sm" onClick={() => setPanel(null)}>
                          Cancelar
                        </Button>
                      </div>
                    </div>
                  )}
                  {historial.length > 0 && (
                    <ul aria-label={`Historial de precio de ${p.nombre}`} className="text-sm text-text-2">
                      {historial.map((h, i) => (
                        <li key={i} className="tnum">{`${pesos(h.anterior)} → ${pesos(h.nuevo)}`}</li>
                      ))}
                    </ul>
                  )}
                </li>
              );
            })}
          </ul>
        </Surface>
      ))}
    </PageLayout>
  );
}
