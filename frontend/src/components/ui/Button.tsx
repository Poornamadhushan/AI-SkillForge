import { forwardRef, type ButtonHTMLAttributes } from 'react';
import { Loader2 } from 'lucide-react';

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
type ButtonSize = 'sm' | 'md' | 'lg';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const variantClasses: Record<ButtonVariant, string> = {
  primary:
    'bg-slate-900 text-white hover:bg-slate-800 dark:bg-brand-600 dark:hover:bg-brand-500 active:scale-[0.99] shadow-[0_8px_20px_-8px_rgba(15,23,42,0.45)] dark:shadow-[0_10px_22px_-8px_rgba(79,70,229,0.55)] hover:-translate-y-0.5 disabled:opacity-60',
  secondary:
    'bg-white/95 dark:bg-[#0c111d]/90 text-slate-800 dark:text-slate-100 border border-slate-200/90 dark:border-white/12 hover:border-slate-300 dark:hover:border-white/22 hover:bg-white dark:hover:bg-[#131b2c] hover:-translate-y-0.5 active:translate-y-0 shadow-sm backdrop-blur-md',
  ghost:
    'text-slate-600 dark:text-slate-300 hover:bg-slate-100/90 dark:hover:bg-white/[0.06]',
  danger:
    'bg-rose-600 text-white hover:bg-rose-500 active:bg-rose-700 shadow-[0_10px_20px_-8px_rgba(225,29,72,0.45)] hover:-translate-y-0.5 active:translate-y-0',
};

const sizeClasses: Record<ButtonSize, string> = {
  sm: 'h-8 px-3.5 text-xs rounded-full gap-1.5',
  md: 'h-9 px-4 text-sm rounded-full gap-2',
  lg: 'h-11 px-6 text-sm rounded-full gap-2',
};

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ variant = 'primary', size = 'md', loading = false, className = '', children, disabled, ...props }, ref) => {
    return (
      <button
        ref={ref}
        disabled={disabled || loading}
        className={`inline-flex items-center justify-center font-medium transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500/60 disabled:pointer-events-none ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
        {...props}
      >
        {loading && <Loader2 className="h-4 w-4 animate-spin" />}
        {children}
      </button>
    );
  }
);

Button.displayName = 'Button';
