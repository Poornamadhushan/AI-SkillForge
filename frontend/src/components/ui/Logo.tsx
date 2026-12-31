import { useId } from 'react';

interface LogoProps {
  compact?: boolean;
}

export function Logo({ compact = false }: LogoProps) {
  const gradId = useId();

  return (
    <div className="flex items-center gap-2.5 select-none">
      <svg
        width="36"
        height="36"
        viewBox="0 0 36 36"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        className="h-9 w-9 shrink-0 drop-shadow-sm"
      >
        <defs>
          <linearGradient
            id={gradId}
            x1="2"
            y1="2"
            x2="34"
            y2="34"
            gradientUnits="userSpaceOnUse"
          >
            <stop offset="0%" stopColor="#6366F1" />
            <stop offset="55%" stopColor="#4F46E5" />
            <stop offset="100%" stopColor="#7C3AED" />
          </linearGradient>
        </defs>
        <rect x="1" y="1" width="34" height="34" rx="10" fill={`url(#${gradId})`} />
        <rect
          x="1.5"
          y="1.5"
          width="33"
          height="33"
          rx="9.5"
          stroke="white"
          strokeOpacity="0.18"
        />
        <path
          d="M18 7.5L20.3 14.2L27 16.5L20.3 18.8L18 25.5L15.7 18.8L9 16.5L15.7 14.2L18 7.5Z"
          fill="white"
        />
        <path
          d="M11.5 27.5H24.5"
          stroke="white"
          strokeOpacity="0.65"
          strokeWidth="2"
          strokeLinecap="round"
        />
      </svg>

      {!compact && (
        <div className="flex flex-col leading-none">
          <span className="text-[17px] font-bold tracking-tight text-slate-900 dark:text-white">
            Skill<span className="text-brand-600 dark:text-brand-400">Forge</span>
          </span>
          <span className="mt-0.5 font-mono text-[9px] font-medium uppercase tracking-[0.2em] text-slate-500 dark:text-slate-400">
            AI Studio
          </span>
        </div>
      )}
    </div>
  );
}
