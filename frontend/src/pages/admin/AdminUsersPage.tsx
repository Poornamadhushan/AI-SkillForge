import { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, Search, Users } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { useAuth } from '../../context/AuthContext';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { AdminUserRow, UserRole } from '../../types/api';

export function AdminUsersPage() {
  const { user: currentUser } = useAuth();
  const [users, setUsers] = useState<AdminUserRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [updatingId, setUpdatingId] = useState<string | null>(null);
  const [limitInputs, setLimitInputs] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await apiService.listAdminUsers();
      setUsers(list);
      const map: Record<string, string> = {};
      list.forEach((u) => {
        map[u.id] =
          u.daily_limit !== null && u.daily_limit !== undefined
            ? String(u.daily_limit)
            : '';
      });
      setLimitInputs(map);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load users.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadUsers();
  }, [loadUsers]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return users;
    return users.filter(
      (u) =>
        u.full_name.toLowerCase().includes(q) ||
        u.email.toLowerCase().includes(q) ||
        u.role.toLowerCase().includes(q)
    );
  }, [users, search]);

  const handleToggleRole = async (u: AdminUserRow) => {
    const nextRole: UserRole = u.role === 'admin' ? 'user' : 'admin';
    setUpdatingId(u.id);
    setError(null);
    try {
      await apiService.updateUser(u.id, { role: nextRole });
      setNotice(`Updated ${u.email} role to ${nextRole}.`);
      await loadUsers();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to change user role.'));
    } finally {
      setUpdatingId(null);
    }
  };

  const handleToggleActive = async (u: AdminUserRow) => {
    setUpdatingId(u.id);
    setError(null);
    try {
      await apiService.updateUser(u.id, { is_active: !u.is_active });
      setNotice(`${u.is_active ? 'Suspended' : 'Activated'} ${u.email}.`);
      await loadUsers();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to change user status.'));
    } finally {
      setUpdatingId(null);
    }
  };

  const handleSaveLimit = async (u: AdminUserRow) => {
    const raw = (limitInputs[u.id] ?? '').trim();
    setUpdatingId(u.id);
    setError(null);
    try {
      if (raw === '') {
        await apiService.updateUser(u.id, { use_default_daily_limit: true });
        setNotice(`Reset ${u.email} to the platform default daily limit.`);
      } else {
        const parsed = Number(raw);
        if (Number.isNaN(parsed) || parsed < 0 || parsed > 10000) {
          setError('Daily limit must be a number between 0 and 10000 (or blank for default).');
          setUpdatingId(null);
          return;
        }
        await apiService.updateUser(u.id, { daily_limit: Math.floor(parsed) });
        setNotice(`Set daily limit for ${u.email} to ${Math.floor(parsed)}/day.`);
      }
      await loadUsers();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to update daily limit.'));
    } finally {
      setUpdatingId(null);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            User Management
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            View accounts, suspend access, change roles, and override per-user daily generation limits.
          </p>
        </div>
        <Button variant="secondary" onClick={() => void loadUsers()} loading={loading}>
          <RefreshCw className="h-4 w-4" />
          Refresh
        </Button>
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

      <div className="relative max-w-md">
        <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
        <input
          type="text"
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          placeholder="Search users by name or email..."
          className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 pl-10 pr-4 py-2 text-sm"
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Users className="h-4 w-4 text-brand-500" />
            Accounts ({filtered.length})
          </CardTitle>
          <CardDescription>
            Leave Custom Limit blank to inherit the platform default daily limit.
          </CardDescription>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 uppercase">
              <tr>
                <th className="py-2.5 pr-4">User</th>
                <th className="py-2.5 pr-4">Role &amp; Status</th>
                <th className="py-2.5 pr-4">Skills</th>
                <th className="py-2.5 pr-4">Today / Limit</th>
                <th className="py-2.5 pr-4">Custom Daily Limit</th>
                <th className="py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {filtered.map((u) => {
                const isSelf = u.id === currentUser?.id;
                return (
                  <tr key={u.id}>
                    <td className="py-3 pr-4">
                      <p className="font-semibold text-slate-900 dark:text-white">
                        {u.full_name} {isSelf && <span className="text-brand-500">(you)</span>}
                      </p>
                      <p className="font-mono text-slate-500 dark:text-slate-400">{u.email}</p>
                    </td>
                    <td className="py-3 pr-4 space-x-1.5">
                      <Badge variant={u.role === 'admin' ? 'brand' : 'neutral'}>
                        {u.role}
                      </Badge>
                      <Badge variant={u.is_active ? 'success' : 'danger'}>
                        {u.is_active ? 'Active' : 'Suspended'}
                      </Badge>
                    </td>
                    <td className="py-3 pr-4 font-mono">{u.skills_count}</td>
                    <td className="py-3 pr-4 font-mono">
                      {u.generations_today} / {u.effective_daily_limit}{' '}
                      <span className="text-slate-400">({u.total_generations} total)</span>
                    </td>
                    <td className="py-3 pr-4">
                      <div className="flex items-center gap-1.5">
                        <input
                          type="text"
                          inputMode="numeric"
                          pattern="[0-9]*"
                          value={limitInputs[u.id] ?? ''}
                          onChange={(e) => {
                            const cleaned = e.target.value.replace(/\D/g, '').replace(/^0+(?=\d)/, '');
                            setLimitInputs((prev) => ({ ...prev, [u.id]: cleaned }));
                          }}
                          placeholder={`Default (${u.effective_daily_limit})`}
                          className="w-28 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-2 py-1 font-mono text-xs tabular-nums"
                        />
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={updatingId === u.id}
                          onClick={() => void handleSaveLimit(u)}
                        >
                          Set
                        </Button>
                      </div>
                    </td>
                    <td className="py-3 text-right space-x-1.5 whitespace-nowrap">
                      <Button
                        size="sm"
                        variant="secondary"
                        disabled={isSelf || updatingId === u.id}
                        onClick={() => void handleToggleRole(u)}
                      >
                        {u.role === 'admin' ? 'Make User' : 'Make Admin'}
                      </Button>
                      <Button
                        size="sm"
                        variant={u.is_active ? 'danger' : 'secondary'}
                        disabled={isSelf || updatingId === u.id}
                        onClick={() => void handleToggleActive(u)}
                      >
                        {u.is_active ? 'Suspend' : 'Activate'}
                      </Button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </CardContent>
      </Card>
    </div>
  );
}
