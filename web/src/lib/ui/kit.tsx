import type { ButtonHTMLAttributes, ReactNode } from "react";

// UI kit primitives. Every color comes from a token (index.css). Sizes: sm | md.
export type Size = "sm" | "md";

const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "ghost";
  size?: Size;
  icon?: ReactNode;
};

/** One primary per screen: the accent is the action, nothing else. Disabled = muted fill, not faded accent. */
export function Button({ variant = "secondary", size = "md", icon, className, children, ...rest }: ButtonProps) {
  return (
    <button
      {...rest}
      className={cx(
        "inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-colors",
        "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent",
        "disabled:cursor-not-allowed disabled:bg-sunken disabled:text-text-2 disabled:border-line",
        size === "sm" ? "h-9 px-4 text-sm" : "h-12 px-6 text-base",
        variant === "primary" && "bg-accent text-accent-ink hover:opacity-90",
        variant === "secondary" && "border border-line bg-surface text-text hover:bg-sunken",
        variant === "ghost" && "text-text-2 hover:bg-sunken hover:text-text",
        className,
      )}
    >
      {icon}
      {children}
    </button>
  );
}

/** The one container level: surface + hairline + the one elevation. Never nest a Surface in a Surface. */
export function Surface({ size = "md", className, children }: { size?: Size; className?: string; children: ReactNode }) {
  return (
    <section
      className={cx(
        "border border-line bg-surface shadow-card",
        size === "sm" ? "rounded-[var(--radius-md)] p-4" : "rounded-[var(--radius-lg)] p-6",
        className,
      )}
    >
      {children}
    </section>
  );
}

export type Tone = "neutral" | "accent" | "ok" | "warn" | "bad";

const toneClass: Record<Tone, string> = {
  neutral: "border border-line bg-sunken text-text-2",
  accent: "bg-accent-soft text-text",
  ok: "bg-ok text-ok-ink",
  warn: "bg-warn text-warn-ink",
  bad: "bg-bad text-bad-ink",
};

export function Chip({ tone = "neutral", size = "md", children }: { tone?: Tone; size?: Size; children: ReactNode }) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-full font-medium whitespace-nowrap",
        size === "sm" ? "h-6 px-2.5 text-xs" : "h-8 px-3 text-sm",
        toneClass[tone],
      )}
    >
      {children}
    </span>
  );
}

/** A number that matters: mono tabular figures, the label quiet under it. */
export function Stat({ label, value, size = "md", tone }: { label: string; value: ReactNode; size?: Size; tone?: "ok" | "warn" }) {
  return (
    <div className="flex flex-col gap-0.5">
      <span
        className={cx(
          "tnum font-semibold leading-tight",
          size === "sm" ? "text-lg" : "text-xl",
          tone === "ok" && "text-ok",
          tone === "warn" && "text-text",
        )}
      >
        {value}
      </span>
      <span className="text-sm text-text-2">{label}</span>
    </div>
  );
}

export type LegendItem = { label: string; colorVar: string };

/** Color legend for data states; colorVar is a token name like "--st-pagado". */
export function Legend({ items, size = "md" }: { items: LegendItem[]; size?: Size }) {
  return (
    <ul className={cx("flex flex-wrap gap-x-4 gap-y-1.5 text-text-2", size === "sm" ? "text-xs" : "text-sm")}>
      {items.map((i) => (
        <li key={i.label} className="inline-flex items-center gap-2">
          <span aria-hidden className="size-2.5 rounded-full" style={{ background: `var(${i.colorVar})` }} />
          {i.label}
        </li>
      ))}
    </ul>
  );
}

export function SectionHeader({ title, aside, size = "md" }: { title: string; aside?: ReactNode; size?: Size }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <h2 className={cx("font-semibold", size === "sm" ? "text-base" : "text-lg")}>{title}</h2>
      {aside && <div className="text-sm text-text-2">{aside}</div>}
    </div>
  );
}

/** The product's data badge: anything seeded or simulated says so (AGENTS.md §1.6). */
export function DemoBadge({ size = "sm" }: { size?: Size }) {
  return (
    <Chip tone="neutral" size={size}>
      Datos de demostración
    </Chip>
  );
}
