interface StatusIndicatorProps {
  state: 'healthy' | 'warning' | 'error' | 'loading';
  label: string;
}

const dotColors: Record<StatusIndicatorProps['state'], string> = {
  healthy: 'bg-emerald-500',
  warning: 'bg-amber-500',
  error: 'bg-rose-500',
  loading: 'bg-slate-400 animate-pulse',
};

export function StatusIndicator({ state, label }: StatusIndicatorProps) {
  return (
    <div className="inline-flex items-center gap-2 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-300 shadow-sm backdrop-blur-md">
      <span className="relative flex h-2 w-2">
        {state === 'healthy' && (
          <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
        )}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${dotColors[state]}`} />
      </span>
      <span>{label}</span>
    </div>
  );
}
