"use client";

import { useEffect, useState } from "react";
import { Run } from "@/lib/api";

/* ---------- score helpers ---------- */

type Tier = { key: "good" | "warn" | "low"; fill: string; text: string; soft: string };

export function scoreTier(score: number): Tier {
  if (score >= 70) return { key: "good", fill: "var(--good)", text: "text-good", soft: "bg-good-soft" };
  if (score >= 40) return { key: "warn", fill: "var(--warn)", text: "text-warn", soft: "bg-warn-soft" };
  return { key: "low", fill: "var(--low)", text: "text-low", soft: "bg-low-soft" };
}

/* The signature element: a job's final score as a filled track, with the
   keyword/semantic blend that produced it shown right underneath. */
export function ScoreMeter({
  final,
  keyword,
  semantic,
}: {
  final: number;
  keyword: number;
  semantic: number;
}) {
  const tier = scoreTier(final);
  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between">
        <span className="font-mono text-2xl font-medium leading-none tabular-nums text-ink">
          {final}
        </span>
        <span className="font-mono text-[11px] uppercase tracking-wider text-ink-3">match</span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-line">
        <div
          className="h-full rounded-full transition-[width] duration-500"
          style={{ width: `${final}%`, background: tier.fill }}
        />
      </div>
      <div className="flex items-center gap-3 font-mono text-[11px] tabular-nums text-ink-3">
        <span>keyword {keyword}</span>
        <span className="text-line-2">·</span>
        <span>semantic {semantic.toFixed(2)}</span>
      </div>
    </div>
  );
}

/* ---------- status ---------- */

export function StatusPill({ status }: { status: Run["status"] }) {
  const map = {
    success: { label: "Success", cls: "bg-good-soft text-good" },
    running: { label: "Running", cls: "bg-accent-soft text-accent" },
    failed: { label: "Failed", cls: "bg-danger-soft text-danger" },
  } as const;
  const s = map[status];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[12px] font-medium ${s.cls}`}
    >
      {status === "running" && (
        <span className="relative flex h-1.5 w-1.5">
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-current opacity-60" />
          <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-current" />
        </span>
      )}
      {s.label}
    </span>
  );
}

/* ---------- buttons ---------- */

type ButtonProps = React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "ghost" | "subtle";
};

export function Button({ variant = "primary", className = "", children, ...rest }: ButtonProps) {
  const base =
    "inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium transition disabled:cursor-not-allowed disabled:opacity-55";
  const variants = {
    primary: "bg-accent text-accent-ink px-4 py-2 hover:bg-accent-2 shadow-sm",
    ghost: "text-ink-2 px-3 py-2 hover:bg-surface-2 hover:text-ink",
    subtle: "bg-surface-2 text-ink px-4 py-2 border border-line hover:border-line-2",
  };
  return (
    <button className={`${base} ${variants[variant]} ${className}`} {...rest}>
      {children}
    </button>
  );
}

/* ---------- misc ---------- */

export function StatTile({ label, value, hint }: { label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="flex flex-col gap-1 rounded-xl border border-line bg-surface p-4">
      <span className="text-[11px] font-medium uppercase tracking-wider text-ink-3">{label}</span>
      <span className="font-mono text-xl font-medium tabular-nums text-ink">{value}</span>
      {hint && <span className="text-xs text-ink-3">{hint}</span>}
    </div>
  );
}

export function EmptyState({ title, hint, action }: { title: string; hint?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center gap-3 rounded-xl border border-dashed border-line-2 bg-surface-2 px-6 py-14 text-center">
      <p className="font-display text-lg font-medium text-ink">{title}</p>
      {hint && <p className="max-w-sm text-sm text-ink-2">{hint}</p>}
      {action}
    </div>
  );
}

export function Spinner({ className = "" }: { className?: string }) {
  return (
    <span
      className={`inline-block h-4 w-4 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent align-[-2px] ${className}`}
    />
  );
}

export function ThemeToggle() {
  const [theme, setTheme] = useState<"light" | "dark" | null>(null);

  useEffect(() => {
    const stored = localStorage.getItem("theme");
    if (stored === "dark" || stored === "light") setTheme(stored);
    else setTheme(window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light");
  }, []);

  const toggle = () => {
    const next = theme === "dark" ? "light" : "dark";
    setTheme(next);
    localStorage.setItem("theme", next);
    document.documentElement.setAttribute("data-theme", next);
  };

  return (
    <button
      onClick={toggle}
      aria-label="Toggle theme"
      className="flex h-8 w-8 items-center justify-center rounded-lg text-ink-2 transition hover:bg-surface-2 hover:text-ink"
    >
      {theme === "dark" ? (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="4" />
          <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
        </svg>
      ) : (
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
        </svg>
      )}
    </button>
  );
}

export function formatDate(iso: string | null): string {
  if (!iso) return "—";
  return new Date(iso).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function relativeTime(iso: string | null): string {
  if (!iso) return "never";
  const diff = Date.now() - new Date(iso).getTime();
  const mins = Math.round(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hours = Math.round(mins / 60);
  if (hours < 24) return `${hours}h ago`;
  const days = Math.round(hours / 24);
  return `${days}d ago`;
}
