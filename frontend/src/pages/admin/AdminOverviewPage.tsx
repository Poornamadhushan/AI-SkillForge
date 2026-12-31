import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowRight,
  Blocks,
  Coins,
  FileWarning,
  RefreshCw,
  Sparkles,
  Users,
} from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { AdminOverview, UsageAnalytics } from '../../types/api';

export function AdminOverviewPage() {
  const [overview, setOverview] = useState<AdminOverview | null>(null);
  const [analytics, setAnalytics] = useState<UsageAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, an] = await Promise.all([
        apiService.getAdminOverview(),
        apiService.getUsageAnalytics(14),
      ]);
      setOverview(ov);
      setAnalytics(an);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load admin overview.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const maxDailyGen = Math.max(
    1,
    ...(analytics?.series.map((d) => d.generations + d.failures) || [1])
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Platform Overview
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real-time snapshot of users, skill generations, failures, and 30-day token spend.
          </p>
        </div>
        <Button variant="secondary" onClick={() => void loadData()} loading={loading}>
          <RefreshCw className="h-4 w-4" />
          Refresh Metrics
        </Button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3 text-xs text-rose-800 dark:text-rose-200">
          {error}
        </div>
      )}

      {overview && !overview.ai_configured && (
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-2xl border border-amber-200 dark:border-amber-800/60 bg-amber-50 dark:bg-amber-950/30 p-4 text-xs text-amber-900 dark:text-amber-200">
          <div className="flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-500" />
            <div>
              <p className="font-semibold">Azure AI Foundry Not Configured</p>
              <p className="mt-0.5 opacity-90">
                Set <code className="font-mono">AZURE_AI_FOUNDRY_ENDPOINT</code>,{' '}
                <code className="font-mono">AZURE_AI_FOUNDRY_API_KEY</code>, and{' '}
                <code className="font-mono">AZURE_AI_DEFAULT_DEPLOYMENT</code> in{' '}
                <code className="font-mono">backend/.env</code> to enable live AI generation for users.
              </p>
            </div>
          </div>
          <Link to="/admin/settings" className="shrink-0">
            <Button size="sm" variant="secondary">
              Inspect Status
            </Button>
          </Link>
        </div>
      )}

      {/* Headline KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Total Users
            </span>
            <Users className="h-4 w-4 text-brand-500" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-slate-900 dark:text-white">
              {overview?.total_users ?? '-'}
            </span>
            <Badge variant={overview?.signups_enabled ? 'success' : 'neutral'}>
              {overview?.signups_enabled ? 'Signups Open' : 'Signups Closed'}
            </Badge>
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            {overview?.active_users ?? 0} active · +{overview?.new_users_7d ?? 0} last 7d
          </p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Saved Skills
            </span>
            <Blocks className="h-4 w-4 text-emerald-500" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-slate-900 dark:text-white">
              {overview?.total_skills ?? '-'}
            </span>
            <Link
              to="/admin/skills"
              className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
            >
              Moderate →
            </Link>
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            {overview?.generations_7d ?? 0} generated in last 7 days
          </p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              Generations Today
            </span>
            <Sparkles className="h-4 w-4 text-violet-500" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-slate-900 dark:text-white">
              {overview?.generations_today ?? '-'}
            </span>
            <Badge variant={(overview?.failures_today ?? 0) > 0 ? 'danger' : 'success'}>
              {overview?.failures_today ?? 0} failures
            </Badge>
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            {(overview?.tokens_today ?? 0).toLocaleString()} tokens used today
          </p>
        </Card>

        <Card className="p-5">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-slate-500 dark:text-slate-400">
              30-Day Usage &amp; Est. Cost
            </span>
            <Coins className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-3 flex items-baseline justify-between">
            <span className="text-2xl font-bold text-slate-900 dark:text-white">
              ${(overview?.cost_30d_usd ?? 0).toFixed(4)}
            </span>
            <Badge variant="brand">Estimate</Badge>
          </div>
          <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
            {(overview?.tokens_30d ?? 0).toLocaleString()} tokens (30d)
          </p>
        </Card>
      </div>

      {/* 14-Day Activity Chart + Quick Admin Actions */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-8">
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>14-Day Generation Activity</CardTitle>
              <Link
                to="/admin/analytics"
                className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
              >
                Full Analytics
                <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
            <CardDescription>
              Daily successful generations (indigo) vs failed attempts (rose).
            </CardDescription>
          </CardHeader>
          <CardContent>
            {analytics && (
              <div className="flex items-end gap-2 h-44 pt-4">
                {analytics.series.map((pt) => {
                  const okHeight = Math.round((pt.generations / maxDailyGen) * 100);
                  const failHeight = Math.round((pt.failures / maxDailyGen) * 100);
                  return (
                    <div
                      key={pt.date}
                      className="flex-1 flex flex-col items-center gap-1.5 h-full justify-end"
                      title={`${pt.date}: ${pt.generations} succeeded, ${pt.failures} failed, ${pt.tokens} tokens`}
                    >
                      <div className="w-full max-w-[26px] flex flex-col justify-end h-32 rounded-t bg-slate-100 dark:bg-slate-800/60 overflow-hidden">
                        {pt.failures > 0 && (
                          <div
                            className="w-full bg-rose-500"
                            style={{ height: `${Math.max(8, failHeight)}%` }}
                          />
                        )}
                        {pt.generations > 0 && (
                          <div
                            className="w-full bg-brand-600"
                            style={{ height: `${Math.max(8, okHeight)}%` }}
                          />
                        )}
                      </div>
                      <span className="text-[10px] font-mono text-slate-400">
                        {pt.date.slice(5)}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </CardContent>
        </Card>

        <Card className="lg:col-span-4">
          <CardHeader>
            <CardTitle>Quick Actions</CardTitle>
            <CardDescription>Common administration workflows</CardDescription>
          </CardHeader>
          <CardContent className="space-y-2.5">
            <Link to="/admin/users" className="block">
              <Button variant="secondary" className="w-full justify-between">
                <span>Manage Users &amp; Daily Limits</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/admin/templates" className="block">
              <Button variant="secondary" className="w-full justify-between">
                <span>Edit Starter Templates</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/admin/logs" className="block">
              <Button variant="secondary" className="w-full justify-between">
                <span className="flex items-center gap-2">
                  <FileWarning className="h-4 w-4 text-rose-500" />
                  Inspect Generation Errors
                </span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/admin/settings" className="block">
              <Button variant="secondary" className="w-full justify-between">
                <span>Platform Settings &amp; Limits</span>
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
