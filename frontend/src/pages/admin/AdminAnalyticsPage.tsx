import { useCallback, useEffect, useState } from 'react';
import { BarChart3, Coins, RefreshCw, Users } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { UsageAnalytics } from '../../types/api';

export function AdminAnalyticsPage() {
  const [days, setDays] = useState<number>(14);
  const [analytics, setAnalytics] = useState<UsageAnalytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async (windowDays: number) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getUsageAnalytics(windowDays);
      setAnalytics(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load usage analytics.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAnalytics(days);
  }, [days, loadAnalytics]);

  const maxTokens = Math.max(1, ...(analytics?.series.map((s) => s.tokens) || [1]));

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Usage &amp; Cost Analytics
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Tokens consumed and estimated USD spend broken down by day and by user.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {[7, 14, 30].map((d) => (
            <button
              key={d}
              type="button"
              onClick={() => setDays(d)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                days === d
                  ? 'bg-brand-600 text-white'
                  : 'border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300'
              }`}
            >
              {d}d
            </button>
          ))}
          <Button
            size="sm"
            variant="secondary"
            loading={loading}
            onClick={() => void loadAnalytics(days)}
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3 text-xs text-rose-800 dark:text-rose-200">
          {error}
        </div>
      )}

      {/* Window Totals */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Generations ({days}d)
          </p>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
            {analytics?.total_generations ?? 0}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Failed Requests ({days}d)
          </p>
          <p className="mt-2 text-2xl font-bold text-rose-600 dark:text-rose-400">
            {analytics?.total_failures ?? 0}
          </p>
        </Card>
        <Card className="p-5">
          <p className="text-xs text-slate-500 dark:text-slate-400">
            Total Tokens ({days}d)
          </p>
          <p className="mt-2 text-2xl font-bold text-slate-900 dark:text-white">
            {(analytics?.total_tokens ?? 0).toLocaleString()}
          </p>
        </Card>
        <Card className="p-5">
          <div className="flex items-center justify-between">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Est. Cost ({days}d)
            </p>
            <Coins className="h-4 w-4 text-amber-500" />
          </div>
          <div className="mt-2 flex items-baseline justify-between">
            <p className="text-2xl font-bold text-slate-900 dark:text-white">
              ${(analytics?.total_cost_usd ?? 0).toFixed(4)}
            </p>
            <Badge variant="brand">Estimate</Badge>
          </div>
        </Card>
      </div>

      {/* Daily Token Chart */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <BarChart3 className="h-4 w-4 text-brand-500" />
            Daily Token Consumption
          </CardTitle>
          <CardDescription>
            Actual model tokens reported per UTC day (configured cost rates in backend/.env).
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-6">
          {analytics && (
            <>
              <div className="flex items-end gap-1.5 h-40 pt-3">
                {analytics.series.map((pt) => {
                  const pct = Math.round((pt.tokens / maxTokens) * 100);
                  return (
                    <div
                      key={pt.date}
                      className="flex-1 flex flex-col items-center gap-1 h-full justify-end"
                      title={`${pt.date}: ${pt.tokens.toLocaleString()} tokens · $${pt.cost_usd.toFixed(6)}`}
                    >
                      <div className="w-full max-w-[24px] h-28 bg-slate-100 dark:bg-slate-800/60 rounded-t flex items-end overflow-hidden">
                        {pt.tokens > 0 && (
                          <div
                            className="w-full bg-brand-600 rounded-t"
                            style={{ height: `${Math.max(8, pct)}%` }}
                          />
                        )}
                      </div>
                      <span className="text-[9px] font-mono text-slate-400">
                        {pt.date.slice(5)}
                      </span>
                    </div>
                  );
                })}
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs font-mono">
                  <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 uppercase font-sans">
                    <tr>
                      <th className="py-2 pr-4">Date (UTC)</th>
                      <th className="py-2 pr-4">Generations</th>
                      <th className="py-2 pr-4">Evaluations</th>
                      <th className="py-2 pr-4">Failures</th>
                      <th className="py-2 pr-4">Tokens</th>
                      <th className="py-2">Est. Cost (USD)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                    {[...analytics.series].reverse().map((pt) => (
                      <tr key={pt.date}>
                        <td className="py-2 pr-4">{pt.date}</td>
                        <td className="py-2 pr-4">{pt.generations}</td>
                        <td className="py-2 pr-4">{pt.evaluations}</td>
                        <td className="py-2 pr-4 text-rose-500">{pt.failures}</td>
                        <td className="py-2 pr-4">{pt.tokens.toLocaleString()}</td>
                        <td className="py-2">${pt.cost_usd.toFixed(6)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      {/* Usage by User */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-4 w-4 text-emerald-500" />
            Usage &amp; Estimated Cost by User ({days}d)
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {!analytics || analytics.top_users.length === 0 ? (
            <p className="text-xs text-slate-500 py-4">No AI usage recorded in this window.</p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 uppercase">
                <tr>
                  <th className="py-2 pr-4">User</th>
                  <th className="py-2 pr-4">Generations</th>
                  <th className="py-2 pr-4">Failures</th>
                  <th className="py-2 pr-4">Total Tokens</th>
                  <th className="py-2">Est. Cost (USD)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                {analytics.top_users.map((u, idx) => (
                  <tr key={u.user_id || idx}>
                    <td className="py-2.5 pr-4">
                      <p className="font-semibold text-slate-900 dark:text-white">
                        {u.full_name || '-'}
                      </p>
                      <p className="font-mono text-slate-500">{u.email}</p>
                    </td>
                    <td className="py-2.5 pr-4 font-mono">{u.generations}</td>
                    <td className="py-2.5 pr-4 font-mono text-rose-500">{u.failures}</td>
                    <td className="py-2.5 pr-4 font-mono">{u.tokens.toLocaleString()}</td>
                    <td className="py-2.5 font-mono">${u.cost_usd.toFixed(6)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
