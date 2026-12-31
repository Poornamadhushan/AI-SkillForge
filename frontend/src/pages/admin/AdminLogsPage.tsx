import { useCallback, useEffect, useState } from 'react';
import { FileWarning, RefreshCw } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { GenerationLogEntry } from '../../types/api';

export function AdminLogsPage() {
  const [statusFilter, setStatusFilter] = useState<'all' | 'success' | 'failed'>('all');
  const [logs, setLogs] = useState<GenerationLogEntry[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadLogs = useCallback(async (filter: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.listGenerationLogs(filter, 100);
      setLogs(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load generation logs.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadLogs(statusFilter);
  }, [statusFilter, loadLogs]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Generation &amp; Troubleshooting Logs
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Audit AI skill generations, quality reviews, latencies, token usage, and detailed failure diagnostics.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {(['all', 'success', 'failed'] as const).map((st) => (
            <button
              key={st}
              type="button"
              onClick={() => setStatusFilter(st)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold capitalize transition-colors ${
                statusFilter === st
                  ? 'bg-brand-600 text-white'
                  : 'border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300'
              }`}
            >
              {st}
            </button>
          ))}
          <Button
            size="sm"
            variant="secondary"
            loading={loading}
            onClick={() => void loadLogs(statusFilter)}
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

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FileWarning className="h-4 w-4 text-brand-500" />
            Recent AI Requests ({logs.length})
          </CardTitle>
          <CardDescription>
            Failed rows display the upstream error code and message to help diagnose configuration or model issues.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {logs.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">
              No log entries match this filter.
            </p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 uppercase">
                <tr>
                  <th className="py-2.5 pr-4">Time (UTC)</th>
                  <th className="py-2.5 pr-4">Status</th>
                  <th className="py-2.5 pr-4">User / Skill</th>
                  <th className="py-2.5 pr-4">Type / Deployment</th>
                  <th className="py-2.5 pr-4">Tokens / Latency</th>
                  <th className="py-2.5">Error Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td className="py-3 pr-4 font-mono whitespace-nowrap">
                      {log.recorded_at.slice(0, 19).replace('T', ' ')}
                    </td>
                    <td className="py-3 pr-4">
                      <Badge variant={log.status === 'failed' ? 'danger' : 'success'}>
                        {log.status}
                      </Badge>
                    </td>
                    <td className="py-3 pr-4">
                      <p className="font-semibold text-slate-900 dark:text-white">
                        {log.skill_name || '-'}
                      </p>
                      <p className="font-mono text-slate-500">
                        {log.user_email || log.user_id || '-'}
                      </p>
                    </td>
                    <td className="py-3 pr-4 font-mono">
                      <p>{log.request_type}</p>
                      <p className="text-slate-500">{log.deployment}</p>
                    </td>
                    <td className="py-3 pr-4 font-mono whitespace-nowrap">
                      <p>
                        {log.total_tokens !== null && log.total_tokens !== undefined
                          ? `${log.total_tokens.toLocaleString()} tok`
                          : '-'}
                      </p>
                      <p className="text-slate-500">
                        {log.latency_ms ? `${Math.round(log.latency_ms)}ms` : '-'}
                      </p>
                    </td>
                    <td className="py-3 max-w-sm">
                      {log.error_code || log.error_message ? (
                        <div className="rounded-lg border border-rose-200 dark:border-rose-900/60 bg-rose-50/70 dark:bg-rose-950/30 p-2 text-[11px] text-rose-800 dark:text-rose-200">
                          {log.error_code && (
                            <p className="font-mono font-semibold">{log.error_code}</p>
                          )}
                          {log.error_message && <p className="mt-0.5">{log.error_message}</p>}
                        </div>
                      ) : (
                        <span className="text-slate-400">-</span>
                      )}
                    </td>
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
