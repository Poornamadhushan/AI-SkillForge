import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { useOutletContext } from 'react-router-dom';
import { Cpu, Database, KeyRound, Save, Server, Settings } from 'lucide-react';
import type { AdminOutletContext } from '../../components/layout/AdminLayout';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type {
  AuthConfigResponse,
  PlatformSettings,
  SystemArchitectureStatus,
} from '../../types/api';

export function AdminSettingsSystemPage() {
  const { health, refreshHealth } = useOutletContext<AdminOutletContext>();
  const [settings, setSettings] = useState<PlatformSettings>({
    signups_enabled: true,
    default_daily_generation_limit: 10,
    max_completion_tokens: 3500,
    ai_review_enabled: true,
    announcement: '',
  });
  const [dailyLimitInput, setDailyLimitInput] = useState('10');
  const [maxTokensInput, setMaxTokensInput] = useState('3500');
  const [systemStatus, setSystemStatus] = useState<SystemArchitectureStatus | null>(null);
  const [authConfig, setAuthConfig] = useState<AuthConfigResponse | null>(null);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const sanitizeIntegerInput = (raw: string) => {
    const digitsOnly = raw.replace(/\D/g, '');
    if (!digitsOnly) return '';
    return digitsOnly.replace(/^0+(?=\d)/, '');
  };

  const loadAll = useCallback(async () => {
    try {
      const [cfg, sys, authCfg] = await Promise.all([
        apiService.getPlatformSettings(),
        apiService.getSystemStatus(),
        apiService.getAuthConfig(),
      ]);
      setSettings(cfg);
      setDailyLimitInput(String(cfg.default_daily_generation_limit));
      setMaxTokensInput(String(cfg.max_completion_tokens));
      setSystemStatus(sys);
      setAuthConfig(authCfg);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load platform settings.'));
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    const parsedDaily = Number(dailyLimitInput);
    const parsedTokens = Number(maxTokensInput);
    if (dailyLimitInput === '' || Number.isNaN(parsedDaily) || parsedDaily < 0 || parsedDaily > 1000) {
      setError('Default Daily Skill Generations must be a number between 0 and 1000.');
      return;
    }
    if (maxTokensInput === '' || Number.isNaN(parsedTokens) || parsedTokens < 256 || parsedTokens > 16000) {
      setError('Max Completion Tokens must be a number between 256 and 16000.');
      return;
    }

    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const payload: PlatformSettings = {
        ...settings,
        default_daily_generation_limit: parsedDaily,
        max_completion_tokens: parsedTokens,
      };
      const updated = await apiService.updatePlatformSettings(payload);
      setSettings(updated);
      setDailyLimitInput(String(updated.default_daily_generation_limit));
      setMaxTokensInput(String(updated.max_completion_tokens));
      setNotice('Platform settings saved and active immediately.');
      await refreshHealth();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to save platform settings.'));
    } finally {
      setSaving(false);
    }
  };

  const inputClass =
    'w-full rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-sm';

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Platform Settings &amp; System Status
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Configure signups, default user quotas, max output tokens, and inspect Azure AI Foundry &amp; storage health.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3 text-xs text-rose-800 dark:text-rose-200">
          {error}
        </div>
      )}
      {notice && (
        <div className="rounded-xl border border-emerald-200 dark:border-emerald-900/60 bg-emerald-50 dark:bg-emerald-950/30 px-4 py-2.5 text-xs text-emerald-800 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {/* Editable Platform Settings */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Settings className="h-4 w-4 text-brand-500" />
            Platform Controls
          </CardTitle>
          <CardDescription>
            Changes take effect immediately across user workspaces without restarting the server.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSave} className="space-y-5">
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Default Daily Skill Generations per User
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  required
                  value={dailyLimitInput}
                  onChange={(e) => setDailyLimitInput(sanitizeIntegerInput(e.target.value))}
                  placeholder="10"
                  className={`${inputClass} font-mono tabular-nums`}
                />
                <p className="text-[11px] text-slate-400">
                  Shown to users as &quot;X of Y left today&quot; (can be overridden per user).
                </p>
              </div>

              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Max Completion Tokens per Generation
                </label>
                <input
                  type="text"
                  inputMode="numeric"
                  pattern="[0-9]*"
                  required
                  value={maxTokensInput}
                  onChange={(e) => setMaxTokensInput(sanitizeIntegerInput(e.target.value))}
                  placeholder="3500"
                  className={`${inputClass} font-mono tabular-nums`}
                />
                <p className="text-[11px] text-slate-400">
                  Caps model output size per request to protect your Azure budget.
                </p>
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <label className="flex items-start gap-3 rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.signups_enabled}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, signups_enabled: e.target.checked }))
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600"
                />
                <div className="text-xs">
                  <p className="font-semibold text-slate-900 dark:text-white">
                    Allow Open Sign-ups
                  </p>
                  <p className="text-slate-500 dark:text-slate-400 mt-0.5">
                    When turned off, new account registration is blocked and only existing users can sign in.
                  </p>
                </div>
              </label>

              <label className="flex items-start gap-3 rounded-xl border border-slate-200 dark:border-slate-800 p-3.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={settings.ai_review_enabled}
                  onChange={(e) =>
                    setSettings((p) => ({ ...p, ai_review_enabled: e.target.checked }))
                  }
                  className="mt-0.5 h-4 w-4 rounded border-slate-300 text-brand-600"
                />
                <div className="text-xs">
                  <p className="font-semibold text-slate-900 dark:text-white">
                    Enable AI Quality Suggestions
                  </p>
                  <p className="text-slate-500 dark:text-slate-400 mt-0.5">
                    Allows users to run optional AI rubric evaluations on top of the free structural quality check.
                  </p>
                </div>
              </label>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                Workspace Announcement Banner (Optional)
              </label>
              <input
                type="text"
                maxLength={300}
                value={settings.announcement}
                onChange={(e) =>
                  setSettings((p) => ({ ...p, announcement: e.target.value }))
                }
                placeholder="Leave blank to hide banner (e.g. Scheduled maintenance tonight at 10 PM UTC)"
                className={inputClass}
              />
            </div>

            <Button type="submit" loading={saving}>
              <Save className="h-4 w-4" />
              Save Platform Settings
            </Button>
          </form>
        </CardContent>
      </Card>

      {/* System Status Cards (Admin-Only Infrastructure View) */}
      <div className="grid gap-6 md:grid-cols-3">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Server className="h-4 w-4 text-brand-500" />
              API Service
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-500">Status</span>
              <Badge variant={health?.status === 'healthy' ? 'success' : 'danger'}>
                {health?.status ?? 'offline'}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Version</span>
              <span className="font-mono">{health?.version ?? '-'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Environment</span>
              <span className="font-mono">{health?.environment ?? '-'}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Uptime</span>
              <span className="font-mono">
                {health ? `${health.uptime_seconds}s` : '-'}
              </span>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Cpu className="h-4 w-4 text-violet-500" />
              Azure AI Foundry
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-500">Connection</span>
              <Badge
                variant={
                  systemStatus?.ai_integration.configured ? 'success' : 'warning'
                }
              >
                {systemStatus?.ai_integration.configured ? 'Configured' : 'Unconfigured'}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Auth Mode</span>
              <span className="font-mono">
                {systemStatus?.ai_integration.auth_mode ?? 'api_key'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Deployment</span>
              <span className="font-mono">
                {systemStatus?.ai_integration.default_deployment ?? '(unset)'}
              </span>
            </div>
            {systemStatus?.ai_integration.missing_fields.length ? (
              <p className="pt-1 text-[11px] font-mono text-amber-600 dark:text-amber-400">
                Missing: {systemStatus.ai_integration.missing_fields.join(', ')}
              </p>
            ) : null}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Database className="h-4 w-4 text-emerald-500" />
              Storage &amp; Prompts
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-2 text-xs">
            <div className="flex justify-between">
              <span className="text-slate-500">Active Adapter</span>
              <Badge variant="success">
                {systemStatus?.storage.backend ?? 'sqlite'}
              </Badge>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Connected</span>
              <span className="font-mono">
                {systemStatus?.storage.connected ? 'Yes' : 'No'}
              </span>
            </div>
            <div className="flex justify-between">
              <span className="text-slate-500">Prompt Blueprints</span>
              <span className="font-mono">
                {systemStatus?.prompt_templates_count ?? 0} loaded
              </span>
            </div>
          </CardContent>
        </Card>
      </div>

      {/* Social OAuth 2.0 Providers Readiness Card */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <KeyRound className="h-4 w-4 text-brand-500" />
            Active Social Login Providers (OAuth 2.0 / OIDC)
          </CardTitle>
          <CardDescription>
            Register the Authorized Redirect URI below in the provider&apos;s developer console and configure Client ID &amp; Secret on the backend.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 md:grid-cols-3 text-xs">
            {(['google', 'github', 'linkedin'] as const)
              .filter((key) =>
                authConfig?.oauth_providers
                  ? authConfig.oauth_providers[key] !== undefined
                  : key === 'google'
              )
              .map((key) => {
              const info = authConfig?.oauth_providers?.[key];
              const label =
                info?.label || (key === 'github' ? 'GitHub' : key === 'linkedin' ? 'LinkedIn' : 'Google');
              const enabled = Boolean(info?.enabled);
              return (
                <div
                  key={key}
                  className="rounded-2xl border border-slate-200/80 dark:border-white/10 bg-slate-50/70 dark:bg-white/[0.02] p-3.5 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-slate-900 dark:text-white">
                      {label}
                    </span>
                    <Badge variant={enabled ? 'success' : 'warning'}>
                      {enabled ? 'Configured' : 'Unconfigured'}
                    </Badge>
                  </div>
                  <p className="font-mono text-[10px] text-slate-500 dark:text-slate-400 break-all">
                    {info?.callback_url ||
                      `http://127.0.0.1:8000/api/v1/auth/oauth/${key}/callback`}
                  </p>
                </div>
              );
            })}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
