import { Camera, MapTrifold, Moon, Sun } from "@phosphor-icons/react";
import type { ReactNode } from "react";

import { navEntries } from "./slots";
import { useTema } from "./theme";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

/** Brand mark: the table sign's ArUco-like marker, drawn from tokens. */
export function BrandMark({ size = 28 }: { size?: number }) {
  // 5x5 marker; 1 = ink cell. A fixed pattern, not a real dictionary id.
  const cells = [
    [1, 1, 1, 1, 1],
    [1, 0, 1, 0, 1],
    [1, 1, 0, 0, 1],
    [1, 0, 0, 1, 1],
    [1, 1, 1, 1, 1],
  ];
  return (
    <svg width={size} height={size} viewBox="0 0 5 5" aria-hidden shapeRendering="crispEdges">
      <rect width="5" height="5" rx="0.6" fill="var(--accent)" />
      {cells.flatMap((row, y) =>
        row.map((c, x) => (c ? null : <rect key={`${x}${y}`} x={x} y={y} width="1" height="1" fill="var(--accent-ink)" />)),
      )}
    </svg>
  );
}

export type NavItem = { path: string; label: string; icon: ReactNode };

export const OWNER_NAV: NavItem[] = [
  { path: "/negocio", label: "Mapa", icon: <MapTrifold size={20} weight="bold" /> },
  { path: "/cobrar", label: "Cobrar", icon: <Camera size={20} weight="bold" /> },
];

function TemaToggle() {
  const { tema, alternar } = useTema();
  const next = tema === "claro" ? "oscuro" : "claro";
  return (
    <button
      type="button"
      onClick={alternar}
      aria-label={`Cambiar a tema ${next}`}
      title={`Tema ${next}`}
      className="grid size-10 place-items-center rounded-full text-text-2 hover:bg-sunken hover:text-text focus-visible:outline-2 focus-visible:outline-accent"
    >
      {tema === "claro" ? <Moon size={20} weight="bold" /> : <Sun size={20} weight="bold" />}
    </button>
  );
}

/** Top bar: brand, segmented views (desktop), theme toggle. At 390 wide the views move to a bottom bar. */
export function NavBar({ current, items, aside }: { current: string; items: NavItem[]; aside?: ReactNode }) {
  return (
    <header className="sticky top-0 z-20 border-b border-line bg-bg">
      <div className="mx-auto flex h-16 max-w-[1200px] items-center gap-4 px-4 md:px-6">
        <a href="/" className="flex items-center gap-2.5 font-semibold">
          <BrandMark />
          <span className="text-base">Apunta y Cobra</span>
        </a>
        {items.length > 0 && (
          <nav aria-label="Vistas" className="ml-4 hidden rounded-full border border-line bg-surface p-1 md:flex">
            {items.map((i) => (
              <a
                key={i.path}
                href={i.path}
                aria-current={current.startsWith(i.path) ? "page" : undefined}
                className={cx(
                  "inline-flex h-9 items-center gap-2 rounded-full px-4 text-sm font-medium",
                  current.startsWith(i.path) ? "bg-text text-bg" : "text-text-2 hover:text-text",
                )}
              >
                {i.icon}
                {i.label}
              </a>
            ))}
          </nav>
        )}
        <div className="ml-auto flex items-center gap-2">
          {aside}
          <TemaToggle />
        </div>
      </div>
    </header>
  );
}

function BottomBar({ current, items }: { current: string; items: NavItem[] }) {
  if (items.length === 0) return null;
  return (
    <nav
      aria-label="Vistas"
      className="fixed inset-x-0 bottom-0 z-20 grid border-t border-line bg-bg pb-[env(safe-area-inset-bottom)] md:hidden"
      style={{ gridTemplateColumns: `repeat(${items.length}, 1fr)` }}
    >
      {items.map((i) => (
        <a
          key={i.path}
          href={i.path}
          aria-current={current.startsWith(i.path) ? "page" : undefined}
          className={cx(
            "flex h-16 flex-col items-center justify-center gap-0.5 text-xs font-medium",
            current.startsWith(i.path) ? "text-accent" : "text-text-2",
          )}
        >
          {i.icon}
          {i.label}
        </a>
      ))}
    </nav>
  );
}

/** Every feature renders inside this shell; a view never builds its own header or nav. */
export function AppShell({
  current,
  items = [...OWNER_NAV, ...navEntries], // features add owner entries as nav.ts files (slots.ts)
  aside,
  children,
}: {
  current: string;
  items?: NavItem[];
  aside?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="min-h-[100dvh] bg-bg text-text">
      <NavBar current={current} items={items} aside={aside} />
      <main className={cx(items.length > 0 && "pb-20 md:pb-0")}>{children}</main>
      <BottomBar current={current} items={items} />
    </div>
  );
}

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: ReactNode; actions?: ReactNode }) {
  return (
    <div className="flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold leading-tight">{title}</h1>
        {subtitle && <p className="mt-1 text-sm text-text-2">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

/**
 * One layout per recipe (DESIGN.md "Screens"):
 * - "map": full-bleed stage + side panel (owner map, Cobrar camera)
 * - "detail": one narrow column (customer table page, ticket)
 * - "flow": centered narrow steps (waiter catalog, forms)
 */
export function PageLayout({
  recipe,
  header,
  stage,
  panel,
  children,
}: {
  recipe: "map" | "detail" | "flow";
  header?: ReactNode;
  stage?: ReactNode;
  panel?: ReactNode;
  children?: ReactNode;
}) {
  if (recipe === "map") {
    return (
      <div className="mx-auto grid max-w-[1200px] gap-6 px-4 py-6 md:grid-cols-[1fr_380px] md:px-6">
        <div className="flex min-w-0 flex-col gap-4">
          {header}
          {stage}
        </div>
        <aside className="flex flex-col gap-4">{panel}</aside>
      </div>
    );
  }
  return (
    <div className={cx("mx-auto flex flex-col gap-6 px-4 py-6", recipe === "detail" ? "max-w-[560px]" : "max-w-[720px]")}>
      {header}
      {children}
    </div>
  );
}
