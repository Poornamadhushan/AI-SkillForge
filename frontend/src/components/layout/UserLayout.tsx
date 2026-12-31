import { useCallback, useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  FolderKanban,
  LayoutGrid,
  LogOut,
  Megaphone,
  Menu,
  Shield,
  Sparkles,
  User,
  Wand2,
  X,
} from 'lucide-react';
import { Logo } from '../ui/Logo';
import { ThemeToggle } from '../ui/ThemeToggle';
import { useAuth } from '../../context/AuthContext';
import { apiService } from '../../services/api';
import type { UserQuota } from '../../types/api';

export interface UserOutletContext {
  quota: UserQuota | null;
  refreshQuota: () => Promise<void>;
  refreshSkillsCount: () => Promise<void>;
}

const pageTitles: Record<string, string> = {
  '/app': 'Create a Skill',
  '/app/skills': 'My Skills',
  '/app/templates': 'Starter Templates',
  '/app/settings': 'Account Settings',
};

export function UserLayout() {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, isAdmin, logout } = useAuth();

  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [quota, setQuota] = useState<UserQuota | null>(null);
  const [skillsCount, setSkillsCount] = useState<number>(0);

  const refreshQuota = useCallback(async () => {
    try {
      const q = await apiService.getWorkspaceQuota();
      setQuota(q);
    } catch {
      // ignore transient quota refresh failure
    }
  }, []);

  const refreshSkillsCount = useCallback(async () => {
    try {
      const list = await apiService.listMySkills();
      setSkillsCount(list.length);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    void refreshQuota();
    void refreshSkillsCount();
  }, [refreshQuota, refreshSkillsCount]);

  const title = location.pathname.startsWith('/app/skills/')
    ? 'Edit Skill'
    : pageTitles[location.pathname] || 'Skill Studio';

  const initials = (user?.full_name || 'U')
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  const navItems = [
    { to: '/app', label: 'Create a Skill', icon: Wand2, end: true },
    {
      to: '/app/skills',
      label: 'My Skills',
      icon: FolderKanban,
      end: false,
      badge: skillsCount > 0 ? String(skillsCount) : undefined,
    },
    { to: '/app/templates', label: 'Templates', icon: LayoutGrid, end: false },
    { to: '/app/settings', label: 'Account', icon: User, end: false },
  ];

  const handleLogout = () => {
    logout();
    navigate('/auth');
  };

  const sidebarBody = (
    <div className="flex h-full flex-col justify-between bg-white/90 dark:bg-[#080d1a]/90 backdrop-blur-xl border-r border-slate-200/80 dark:border-white/10">
      <div>
        <div className="flex h-16 items-center justify-between px-4 border-b border-slate-200/80 dark:border-white/10">
          <Link to="/" onClick={() => setMobileOpen(false)} className="focus:outline-none">
            <Logo compact={collapsed} />
          </Link>
          <button
            type="button"
            onClick={() => setCollapsed((p) => !p)}
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
            className="hidden lg:inline-flex h-8 w-8 items-center justify-center rounded-full border border-transparent hover:border-slate-200/80 dark:hover:border-white/10 text-slate-400 hover:bg-slate-100 dark:hover:bg-white/[0.06] hover:text-slate-700 dark:hover:text-slate-200 transition-all"
          >
            {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
          </button>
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
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setMobileOpen(false)}
                title={collapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex items-center justify-between gap-3 rounded-full px-3.5 py-2.5 text-sm font-medium transition-all ${
                    isActive
                      ? 'bg-brand-600 text-white shadow-[0_8px_18px_-6px_rgba(79,70,229,0.55)]'
                      : 'text-slate-600 dark:text-slate-400 hover:bg-slate-100/90 dark:hover:bg-white/[0.05] hover:text-slate-900 dark:hover:text-slate-200'
                  } ${collapsed ? 'justify-center px-2.5' : ''}`
                }
              >
                <span className="flex items-center gap-3 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  {!collapsed && <span className="truncate">{item.label}</span>}
                </span>
                {!collapsed && item.badge && (
                  <span className="rounded-full bg-black/10 dark:bg-white/15 px-2 py-0.5 text-[11px] font-semibold">
                    {item.badge}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>
      </div>

      <div className="p-3 space-y-2.5">
        {!collapsed && quota && (
          <div className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50/90 dark:bg-white/[0.03] p-3.5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-medium text-slate-600 dark:text-slate-300">
                Daily Allowance
              </span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {quota.remaining} of {quota.daily_limit} left
              </span>
            </div>
            <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-white/10">
              <div
                className="h-full rounded-full bg-brand-600 transition-all"
                style={{
                  width: `${
                    quota.daily_limit > 0
                      ? Math.min(100, Math.round((quota.remaining / quota.daily_limit) * 100))
                      : 0
                  }%`,
                }}
              />
            </div>
          </div>
        )}

        {isAdmin && (
          <Link
            to="/admin"
            onClick={() => setMobileOpen(false)}
            title="Open Admin Panel"
            className={`flex items-center justify-between rounded-full border border-brand-200/80 dark:border-brand-400/25 bg-brand-50/80 dark:bg-brand-500/15 px-3.5 py-2.5 text-xs font-semibold text-brand-700 dark:text-brand-300 hover:bg-brand-100/80 dark:hover:bg-brand-500/25 transition-colors ${
              collapsed ? 'justify-center px-2.5' : ''
            }`}
          >
            <span className="flex items-center gap-2">
              <Shield className="h-4 w-4 shrink-0" />
              {!collapsed && <span>Admin Panel</span>}
            </span>
            {!collapsed && <ArrowUpRight className="h-3.5 w-3.5" />}
          </Link>
        )}
      </div>
    </div>
  );

  return (
    <div className="min-h-screen overflow-x-clip flex bg-[#f8fafc] dark:bg-[#070a12] text-slate-900 dark:text-slate-100">
      <aside
        className={`hidden lg:block shrink-0 transition-all duration-200 ${
          collapsed ? 'w-[74px]' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">{sidebarBody}</div>
      </aside>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-sm"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-10 h-full w-64">{sidebarBody}</aside>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        {quota?.announcement && (
          <div className="bg-brand-600 text-white px-4 py-2 text-xs font-medium flex items-center justify-center gap-2">
            <Megaphone className="h-3.5 w-3.5 shrink-0" />
            <span>{quota.announcement}</span>
          </div>
        )}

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
            <h1 className="font-display text-sm sm:text-base font-bold text-slate-900 dark:text-white truncate">
              {title}
            </h1>
          </div>

          <div className="flex items-center gap-1.5 sm:gap-2.5 shrink-0">
            {quota && (
              <div
                title="Remaining skill generations for today"
                className="inline-flex items-center gap-1 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-2.5 sm:px-3 py-1.5 text-[11px] sm:text-xs font-medium text-slate-700 dark:text-slate-200 shadow-sm backdrop-blur-md whitespace-nowrap tabular-nums"
              >
                <Sparkles className="h-3.5 w-3.5 text-brand-500 shrink-0" />
                <span>
                  <strong>{quota.remaining}</strong>
                  <span className="hidden sm:inline"> of {quota.daily_limit} left today</span>
                  <span className="sm:hidden">/{quota.daily_limit}</span>
                </span>
              </div>
            )}

            <ThemeToggle />

            {user && (
              <Link
                to="/app/settings"
                className="hidden sm:inline-flex items-center gap-2 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 pl-1.5 pr-3 h-9 text-xs font-medium text-slate-700 dark:text-slate-300 shadow-sm hover:border-brand-500/35 transition-all"
              >
                {user.avatar_url ? (
                  <img
                    src={user.avatar_url}
                    alt={user.full_name}
                    referrerPolicy="no-referrer"
                    className="h-6 w-6 rounded-full object-cover ring-1 ring-slate-200 dark:ring-white/15"
                  />
                ) : (
                  <span className="h-6 w-6 rounded-full bg-brand-600 text-white flex items-center justify-center text-[10px] font-bold">
                    {initials}
                  </span>
                )}
                <span className="max-w-[120px] truncate">{user.full_name}</span>
              </Link>
            )}

            <button
              type="button"
              onClick={handleLogout}
              title="Sign out"
              aria-label="Sign out"
              className="inline-flex h-9 items-center gap-1.5 rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 px-3 text-xs font-medium text-slate-600 dark:text-slate-300 shadow-sm hover:border-brand-500/35 hover:text-slate-900 dark:hover:text-white transition-all"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden md:inline">Sign Out</span>
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6 lg:p-8 max-w-6xl w-full mx-auto">
          <Outlet context={{ quota, refreshQuota, refreshSkillsCount }} />
        </main>
      </div>
    </div>
  );
}
