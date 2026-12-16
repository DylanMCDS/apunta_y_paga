import { useEffect, useState } from "react";

import { api } from "../../lib/api";
import { Button } from "../../lib/ui";

// Every number here comes from IDEA.md §10 (or is marked as demo data). Sources are cited as IDEA.md cites them.
const FUENTES = {
  sunday: "https://sundayapp.com/?p=34106",
  codi: "https://marketing4ecommerce.mx/pagos-digitales-codi-usuarios-en-mexico/",
  evento: "https://hackatonmexico.com/",
};

const PASOS = [
  {
    n: "1",
    verbo: "Escanea",
    texto: "El cliente escanea el QR de su mesa y ve la cuenta en vivo en su celular.",
  },
  {
    n: "2",
    verbo: "Apunta",
    texto: "Apunta la cámara al letrero de la mesa. Cobrar la reconoce por su marcador y muestra lo que debe.",
  },
  {
    n: "3",
    verbo: "Cobra",
    texto: "Toca Cobrar a todos. Cada persona recibe el cobro CoDi en la app de su banco, y la mesa pasa a pagada al confirmarse.",
  },
];

const NUMEROS = [
  {
    cifra: "10 a 15 min",
    texto: "por mesa: el ahorro de tiempo que, según sunday, da su app de cuenta en la mesa.",
    fuente: "idea §2.1, no re-verificada",
    url: FUENTES.sunday,
  },
  {
    cifra: "21 millones",
    texto: "de usuarios de CoDi validados (jun 2025), con poco uso real.",
    fuente: "idea §18, no re-verificada",
    url: FUENTES.codi,
  },
];

function irADemo() {
  location.assign("/negocio");
}

// Type sizes on this page: 48 (display), 20 (headings, lead), 16 (body), 14 (secondary). Nothing else.
export function Landing() {
  const [salud, setSalud] = useState("comprobando…");
  useEffect(() => {
    api<{ status: string }>("/health")
      .then((body) => setSalud(body.status))
      .catch(() => setSalud("sin conexión"));
  }, []);

  return (
    <div className="bg-bg text-text">
      {/* Mobile order: headline, capture, lead, CTA. Desktop: headline, lead, CTA, then the capture at 1040 px. */}
      <section className="mx-auto flex max-w-[1200px] flex-col gap-4 px-6 pt-8 pb-12 md:pt-8">
        <h1 className="order-1 text-2xl font-semibold tracking-tight">Apunta tu celular a la mesa. Cobra.</h1>
        <div className="order-3 md:order-2">
          <p className="text-lg text-text-2">
            Cobra a toda la mesa con un CoDi que llega a la app del banco de cada cliente.
          </p>
          <p className="mt-2 text-base">Para fondas, taquerías y bares.</p>
          <div className="mt-5">
            <Button variant="primary" size="md" onClick={irADemo}>
              Probar la demo
            </Button>
          </div>
        </div>
        <figure className="order-2 m-0 md:order-3">
          <picture>
            <source media="(max-width: 767px)" srcSet="/landing/cobrar-mesa4-390.png" />
            <img
              src="/landing/cobrar-mesa4-1024.png"
              width={1024}
              height={528}
              alt="Pantalla de Cobrar: la cámara detecta el letrero de la Mesa 4 con un marco morado. La tarjeta de cobro muestra a Ana con $101.20, a Luis con $101.20, con subtotal $184.00, propina $18.40 y el total de $202.40."
              className="block h-auto w-full rounded-[var(--radius-lg)] border border-line"
            />
          </picture>
          <figcaption className="mt-3 text-sm text-text-2">
            Captura real de la app con datos de demostración: la mesa 4 con dos personas.
          </figcaption>
        </figure>
      </section>

      <section id="demo" className="scroll-mt-4 border-t border-line">
        <div className="mx-auto max-w-[1200px] px-6 py-12">
          <h2 className="text-lg font-semibold">Mira cómo funciona (56 s)</h2>
          <video
            className="mt-6 block h-auto w-full rounded-[var(--radius-lg)] border border-line bg-black"
            controls
            preload="metadata"
            playsInline
            poster="/landing/demo-poster.jpg"
            src="/landing/demo.mp4"
            aria-label="Video demo de Apunta y Cobra: escanear, ordenar, apuntar, cobrar con CoDi real y confirmar el pago."
          />
          <p className="mt-3 text-sm text-text-2">
            Pantallas de la app con datos de demostración y capturas del cobro CoDi real de $0.10 hecho con pey
            (datos personales difuminados). Voz sintética: Kokoro.
          </p>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="mx-auto max-w-[1200px] px-6 py-12">
          <h2 className="text-lg font-semibold">Qué es</h2>
          <p className="mt-4 max-w-[760px] text-lg leading-relaxed">
            Para fondas, taquerías, barberías, talleres y bares que pierden minutos de personal por mesa con la terminal, la
            cuenta y el cambio, y pagan comisiones de tarjeta, Apunta y Cobra les permite apuntar el celular a una mesa y
            enviar un cobro CoDi que llega a la app del banco del cliente, confirmado al instante.
          </p>
          <p className="mt-4 max-w-[760px] text-base leading-relaxed text-text-2">
            A diferencia de las apps de pago por QR en la mesa (sunday, Qlub, SumUp Table Pay, Toast Pay), que se centran en
            la tarjeta, empiezan en el cliente y necesitan un punto de venta, aquí el negocio cobra con un gesto y sin
            hardware extra.
          </p>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="mx-auto max-w-[1200px] px-6 py-12">
          <h2 className="text-lg font-semibold">Tres pasos</h2>
          <ol className="mt-6 grid gap-8 md:grid-cols-3">
            {PASOS.map((paso) => (
              <li key={paso.n} className="border-t-2 border-text pt-4">
                <span className="font-mono text-sm text-text-2 tnum">{paso.n}</span>
                <h3 className="mt-1 text-lg font-semibold">{paso.verbo}</h3>
                <p className="mt-2 text-base leading-relaxed text-text-2">{paso.texto}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="mx-auto max-w-[1200px] px-6 py-12">
          <h2 className="text-lg font-semibold">Los números, con su fuente</h2>
          <ul className="mt-6 grid gap-8 md:grid-cols-2">
            {NUMEROS.map((numero) => (
              <li key={numero.cifra}>
                <p className="font-mono text-2xl font-semibold tnum">{numero.cifra}</p>
                <p className="mt-2 text-base leading-relaxed">{numero.texto}</p>
                <p className="mt-2 text-sm text-text-2">Fuente: {numero.fuente}</p>
                <a href={numero.url} className="mt-1 block break-all text-sm underline underline-offset-2" target="_blank" rel="noreferrer">
                  {numero.url}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="mx-auto max-w-[1200px] px-6 py-12">
          <h2 className="text-lg font-semibold">Pruébala tú</h2>
          <p className="mt-4 max-w-[640px] text-base leading-relaxed text-text-2">
            Abre el mapa del negocio de demostración y revisa sus mesas. Los datos son de prueba.
          </p>
          <div className="mt-8">
            <Button variant="primary" size="md" onClick={irADemo}>
              Probar la demo
            </Button>
          </div>
        </div>
      </section>

      <footer className="border-t border-line">
        <div className="mx-auto max-w-[1200px] space-y-2 px-6 py-8 text-sm text-text-2">
          <p>Apunta y Cobra, proyecto para la Hackatón México 2026 (pey, AI Builders México, SpaceXAI).</p>
          <p>
            Datos de demostración, no cifras de un negocio real. Evento:{" "}
            <a href={FUENTES.evento} className="underline underline-offset-2" target="_blank" rel="noreferrer">
              hackatonmexico.com
            </a>
          </p>
          <p>
            Servidor: <span data-testid="health">{salud}</span>
          </p>
        </div>
      </footer>
    </div>
  );
}
