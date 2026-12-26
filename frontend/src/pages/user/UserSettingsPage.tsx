import { useOutletContext } from 'react-router-dom';
import { Moon, ShieldCheck, Sparkles, Sun, User } from 'lucide-react';
import type { UserOutletContext } from '../../components/layout/UserLayout';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { useTheme } from '../../context/ThemeContext';
import { useAuth } from '../../context/AuthContext';

const providerLabels: Record<string, string> = {
  email: 'Email & Password',
  google: 'Google',
  github: 'GitHub',
  linkedin: 'LinkedIn',
};

export function UserSettingsPage() {
  const { theme, setTheme } = useTheme();
  const { user } = useAuth();
  const { quota } = useOutletContext<UserOutletContext>();

  return (
    <div className="space-y-6 max-w-2xl">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Account Settings
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Manage your profile details, connected sign-in methods, daily allowance, and theme preference.
        </p>
      </div>

      {user && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <User className="h-4 w-4 text-brand-500" />
              Your Profile
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-3 text-sm">
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-white/10">
              <span className="text-slate-500 dark:text-slate-400">Full Name</span>
              <span className="flex items-center gap-2 font-medium">
                {user.avatar_url && (
                  <img
                    src={user.avatar_url}
                    alt={user.full_name}
                    referrerPolicy="no-referrer"
                    className="h-6 w-6 rounded-full object-cover ring-1 ring-slate-200 dark:ring-white/15"
                  />
                )}
                <span>{user.full_name}</span>
              </span>
            </div>
            <div className="flex items-center justify-between py-1.5 border-b border-slate-100 dark:border-white/10">
              <span className="text-slate-500 dark:text-slate-400">Email Address</span>
              <span className="font-mono text-xs">{user.email}</span>
            </div>
            <div className="flex items-center justify-between py-1.5 gap-3">
              <span className="text-slate-500 dark:text-slate-400">Sign-In Methods</span>
              <div className="flex flex-wrap items-center justify-end gap-1.5">
                {(user.auth_providers?.length ? user.auth_providers : ['email']).map((p) => (
                  <Badge key={p} variant="brand">
                    <ShieldCheck className="h-3 w-3" />
                    {providerLabels[p] || p}
                  </Badge>
                ))}
              </div>
            </div>
          </CardContent>
        </Card>
      )}

      {quota && (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-brand-500" />
              Daily Skill Generation Allowance
            </CardTitle>
            <CardDescription>
              Your daily allowance resets automatically every day at midnight UTC.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <div className="flex items-baseline justify-between">
              <span className="text-2xl font-bold text-slate-900 dark:text-white">
                {quota.remaining} of {quota.daily_limit} left today
              </span>
              <span className="text-xs text-slate-500 dark:text-slate-400">
                {quota.used_today} used today
              </span>
            </div>
            <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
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
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Appearance</CardTitle>
          <CardDescription>
            Choose between Dark and Light modes.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button
            variant={theme === 'dark' ? 'primary' : 'secondary'}
            onClick={() => setTheme('dark')}
          >
            <Moon className="h-4 w-4" />
            Dark Mode
          </Button>
          <Button
            variant={theme === 'light' ? 'primary' : 'secondary'}
            onClick={() => setTheme('light')}
          >
            <Sun className="h-4 w-4" />
            Light Mode
          </Button>
        </CardContent>
      </Card>
    </div>
  );
}
