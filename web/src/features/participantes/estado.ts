import { useEffect, useState } from "react";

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

/** Live participants of a table session, built from its websocket events. */
export function usePersonas(sesionId: number | string | null): Persona[] {
  const { last } = useRealtime<Evento>(sesionId == null ? null : `sesion/${sesionId}`);
  const [personas, setPersonas] = useState<Persona[]>([]);
  useEffect(() => {
    if (last) setPersonas((actual) => aplicar(actual, last, Date.now()));
  }, [last]);
  return personas;
}

export const nombreDe = (p: Persona) => p.nombre?.trim() || "Alguien";
