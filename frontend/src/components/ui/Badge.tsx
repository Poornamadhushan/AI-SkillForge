import type { ReactNode } from 'react';

type BadgeVariant = 'neutral' | 'brand' | 'success' | 'warning' | 'danger';

const badgeStyles: Record<BadgeVariant, string> = {
  neutral:
    'bg-slate-100/90 text-slate-700 border-slate-200/90 dark:bg-white/[0.06] dark:text-slate-300 dark:border-white/10',
  brand:
    'bg-brand-50/90 text-brand-700 border-brand-200/80 dark:bg-brand-500/15 dark:text-brand-300 dark:border-brand-400/25',
  success:
    'bg-emerald-50/90 text-emerald-700 border-emerald-200/80 dark:bg-emerald-500/15 dark:text-emerald-300 dark:border-emerald-400/25',
  warning:
    'bg-amber-50/90 text-amber-700 border-amber-200/80 dark:bg-amber-500/15 dark:text-amber-300 dark:border-amber-400/25',
  danger:
    'bg-rose-50/90 text-rose-700 border-rose-200/80 dark:bg-rose-500/15 dark:text-rose-300 dark:border-rose-400/25',
};

export function Badge({
  variant = 'neutral',
  className = '',
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-tight backdrop-blur-sm ${badgeStyles[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
