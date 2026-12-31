import { useCallback, useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  BarChart3,
  Blocks,
  FileWarning,
  LayoutDashboard,
  LayoutGrid,
  LogOut,
  Menu,
  RefreshCw,
  Settings,
  Shield,
  Users,
  X,
} from 'lucide-react';
import { Logo } from '../ui/Logo';
import { ThemeToggle } from '../ui/ThemeToggle';
import { StatusIndicator } from '../ui/StatusIndicator';
import { Badge } from '../ui/Badge';
import { useAuth } from '../../context/AuthContext';
import { apiService } from '../../services/api';
import type { HealthStatusPayload } from '../../types/api';

export interface AdminOutletContext {
  health: HealthStatusPayload | null;
  refreshHealth: () => Promise<void>;
}

const adminNav = [
  { to: '/admin', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/admin/users', label: 'Users & Quotas', icon: Users, end: false },
  { to: '/admin/analytics', label: 'Usage & Cost', icon: BarChart3, end: false },
  { to: '/admin/skills', label: 'Skill Moderation', icon: Blocks, end: false },
  { to: '/admin/templates', label: 'Starter Templates', icon: LayoutGrid, end: false },
  { to: '/admin/logs', label: 'Generation Logs', icon: FileWarning, end: false },
  { to: '/admin/settings', label: 'Settings & System', icon: Settings, end: false },
];

const routeTitles: Record<string, string> = {
  '/admin': 'Admin Overview',
  '/admin/users': 'User Management & Daily Limits',
  '/admin/analytics': 'Usage & Cost Analytics',
  '/admin/skills': 'User Skill Moderation',
  '/admin/templates': 'Starter Templates Manager',
  '/admin/logs': 'Generation & Error Logs',
  '/admin/settings': 'Platform Settings & System Status',
};

export function AdminLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState<HealthStatusPayload | null>(null);
  const [healthLoading, setHealthLoading] = useState(true);
  const [healthError, setHealthError] = useState(false);

  const refreshHealth = useCallback(async () => {
    setHealthLoading(true);
    try {
      const data = await apiService.getHealth();
      setHealth(data);
      setHealthError(false);
    } catch {
      setHealth(null);
      setHealthError(true);
    } finally {
      setHealthLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
  }, [refreshHealth]);

  const title = routeTitles[location.pathname] || 'Admin Panel';

  const statusState = healthLoading
    ? 'loading'
    : healthError
      ? 'error'
      : health?.status === 'healthy'
        ? 'healthy'
        : 'warning';

  const statusLabel = healthLoading
    ? 'Checking...'
    : healthError
      ? 'API Offline'
      : `API · ${health?.storage.backend ?? 'sqlite'} · ${
          health?.ai_integration.configured ? 'AI Ready' : 'AI Unconfigured'
        }`;

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white/90 dark:bg-[#080d1a]/90 backdrop-blur-xl border-r border-slate-200/80 dark:border-white/10">
      <div>
        <div className="flex h-16 items-center justify-between px-4 border-b border-slate-200/80 dark:border-white/10">
          <div className="flex items-center gap-2">
            <Logo compact />
            <div className="leading-tight">
              <p className="font-display text-sm font-bold text-slate-900 dark:text-white">
                SkillForge
              </p>
              <p className="text-[10px] font-semibold uppercase tracking-wider text-brand-600 dark:text-brand-400">
                Admin Console
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
            className="lg:hidden inline-flex h-8 w-8 items-center justify-center rounded-full text-slate-400 hover:bg-slate-100 dark:hover:bg-white/[0.06]"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="p-3 space-y-1.5">
          {adminNav.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-full px-3.5 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-brand-600 text-white shadow-[0_8px_18px_-6px_rgba(79,70,229,0.55)]'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/90 dark:hover:bg-white/[0.05] hover:text-slate-900 dark:hover:text-slate-200'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="p-3 border-t border-slate-200/80 dark:border-white/10">
        <Link
          to="/app"
          onClick={() => setMobileOpen(false)}
          className="flex items-center justify-center gap-2 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-3.5 py-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200 shadow-sm hover:border-brand-500/35 transition-all"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          <span>Back to Skill Studio</span>
        </Link>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen overflow-x-clip flex bg-[#f8fafc] dark:bg-[#070a12] text-slate-900 dark:text-slate-100">
      <aside className="hidden lg:block w-64 shrink-0">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full w-64">{sidebarContent}</aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-2 border-b border-slate-200/80 dark:border-white/10 bg-white/85 dark:bg-[#080d1a]/85 backdrop-blur-xl px-3 sm:px-6">
          <div className="flex items-center gap-2.5 sm:gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open menu"
              className="lg:hidden shrink-0 inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 text-slate-600 dark:text-slate-300"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="flex items-center gap-2 min-w-0">
              <Shield className="hidden sm:block h-4 w-4 text-brand-500 shrink-0" />
              <h1 className="font-display text-sm sm:text-base font-bold text-slate-900 dark:text-white truncate">
                {title}
              </h1>
            </div>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
            <div className="hidden md:block">
              <StatusIndicator state={statusState} label={statusLabel} />
            </div>
            <button
              type="button"
              onClick={() => void refreshHealth()}
              title="Refresh system health"
              aria-label="Refresh system health"
              className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 text-slate-600 dark:text-slate-300 shadow-sm hover:-translate-y-0.5 hover:border-brand-500/40 transition-all"
            >
              <RefreshCw className={`h-4 w-4 ${healthLoading ? 'animate-spin' : ''}`} />
            </button>
            <ThemeToggle />
            {user && (
              <div className="hidden sm:inline-flex items-center gap-2 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-3 h-9 text-xs font-medium shadow-sm">
                <Activity className="h-3.5 w-3.5 text-brand-500" />
                <span className="max-w-[110px] truncate">{user.full_name}</span>
                <Badge variant="brand">admin</Badge>
              </div>
            )}
            <button
              type="button"
              onClick={() => {
                logout();
                navigate('/auth');
              }}
              className="inline-flex h-9 items-center gap-1.5 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-3 text-xs font-medium text-slate-600 dark:text-slate-300 shadow-sm hover:border-brand-500/35 hover:text-slate-900 dark:hover:text-white transition-all"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto">
          <Outlet context={{ health, refreshHealth }} />
        </main>
      </div>
    </div>
  );
}
