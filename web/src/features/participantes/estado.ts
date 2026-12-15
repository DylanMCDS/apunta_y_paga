import { useEffect, useRef, useState } from "react";

import { api } from "../../lib/api";
import { useRealtime } from "../../lib/realtime";

/** A participant as the realtime events (sesion/{id}) describe them. */
export type Persona = { id: number; estado: string; nombre?: string; desde: number };

type Evento = { tipo?: string; detalle?: { participante_id?: number; estado?: string; nombre?: string } };

const ESTADO_DE: Record<string, string> = {
  participante_pendiente: "pendiente",
  participante_aprobado: "activo",
  participante_rechazado: "rechazado",
  participante_removido: "removido",
  participante_unido: "activo",
};

/** Pure: fold one event into the known participants (newest state wins). */
export function aplicar(personas: Persona[], evento: Evento | null, ahora: number): Persona[] {
  const id = evento?.detalle?.participante_id;
  const estado = evento?.tipo ? ESTADO_DE[evento.tipo] : undefined;
  if (id == null || !estado) return personas;
  const previa = personas.find((p) => p.id === id);
  const persona: Persona = {
    id,
    estado,
    nombre: evento?.detalle?.nombre ?? previa?.nombre,
    desde: previa && previa.estado === estado ? previa.desde : ahora,
  };
  return previa ? personas.map((p) => (p.id === id ? persona : p)) : [...personas, persona];
}

type Fila = { participante_id: number; nombre?: string | null; estado: string; pendiente_desde?: number | null };
type Lista = { participantes?: Fila[]; participante_id?: number | null; es_anfitrion?: boolean };

/** Pure: merge the authorized list into what live events already said (events newer than the read win). */
export function sembrar(personas: Persona[], lista: Lista, vivos: ReadonlySet<number>, ahora: number): Persona[] {
  const filas = Array.isArray(lista.participantes) ? lista.participantes : [];
  const base = filas
    .filter((f) => !vivos.has(f.participante_id))
    .map<Persona>((f) => ({
      id: f.participante_id,
      estado: f.estado,
      nombre: f.nombre ?? undefined,
      desde: f.pendiente_desde != null ? f.pendiente_desde * 1000 : ahora,
    }));
  const ids = new Set(base.map((p) => p.id));
  return [...base, ...personas.filter((p) => !ids.has(p.id))];
}

export type Personas = {
  personas: Persona[];
  /** Authoritative: the server says this caller is the host (null until the read answers). */
  esAnfitrion: boolean | null;
};

/** Participants of a table session: seeded from the authorized read, reconciled with its live events. */
export function usePersonas(sesionId: number | string | null, miId: number | null = null): Personas {
  const { last } = useRealtime<Evento>(sesionId == null ? null : `sesion/${sesionId}`);
  const [personas, setPersonas] = useState<Persona[]>([]);
  const [esAnfitrion, setEsAnfitrion] = useState<boolean | null>(null);
  const vivos = useRef(new Set<number>());

  useEffect(() => {
    if (sesionId == null) return;
    let activo = true;
    api<Lista>(`/sesiones/${sesionId}/participantes`)
      .then((lista) => {
        if (!activo) return;
        setEsAnfitrion(lista?.es_anfitrion === true);
        setPersonas((actual) => sembrar(actual, lista ?? {}, vivos.current, Date.now()));
      })
      .catch(() => {
        // a joiner still waiting (or turned away) is refused the list: show the waiting state until an event says otherwise
        if (!activo || miId == null) return;
        setEsAnfitrion(false);
        setPersonas((actual) =>
          actual.some((p) => p.id === miId) ? actual : [...actual, { id: miId, estado: "pendiente", desde: Date.now() }],
        );
      });
    return () => {
      activo = false;
    };
  }, [sesionId, miId]);

  useEffect(() => {
    if (!last) return;
    const id = last.detalle?.participante_id;
    if (id != null) vivos.current.add(id);
    setPersonas((actual) => aplicar(actual, last, Date.now()));
  }, [last]);
  return { personas, esAnfitrion };
}

export const nombreDe = (p: Persona) => p.nombre?.trim() || "Alguien";
