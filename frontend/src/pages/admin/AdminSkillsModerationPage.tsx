import { useCallback, useEffect, useState } from 'react';
import { Blocks, Eye, RefreshCw, Search, Trash2, X } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { AdminSkillRow } from '../../types/api';

export function AdminSkillsModerationPage() {
  const [skills, setSkills] = useState<AdminSkillRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [inspecting, setInspecting] = useState<AdminSkillRow | null>(null);
  const [selectedFile, setSelectedFile] = useState<string>('');
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadSkills = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const rows = await apiService.listAdminSkills(search, category);
      setSkills(rows);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load skills for moderation.'));
    } finally {
      setLoading(false);
    }
  }, [search, category]);

  useEffect(() => {
    void loadSkills();
  }, [loadSkills]);

  const handleRemove = async (skill: AdminSkillRow) => {
    setError(null);
    try {
      await apiService.moderateDeleteSkill(skill.id);
      setSkills((prev) => prev.filter((s) => s.id !== skill.id));
      if (inspecting?.id === skill.id) setInspecting(null);
      setNotice(`Removed skill "${skill.name}" (${skill.id}).`);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to remove skill.'));
    }
  };

  const activeInspectFile =
    inspecting?.files.find((f) => f.path === selectedFile) ||
    inspecting?.files[0] ||
    null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Skill Moderation
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Inspect or remove any user&apos;s generated or manually saved skill packages.
          </p>
        </div>
        <Button variant="secondary" onClick={() => void loadSkills()} loading={loading}>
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

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by skill name, description, or owner email..."
            className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 pl-10 pr-4 py-2 text-sm"
          />
        </div>

        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm"
        >
          <option value="all">All Categories</option>
          <option value="engineering">Engineering</option>
          <option value="documentation">Documentation</option>
          <option value="testing">Testing</option>
          <option value="security">Security</option>
          <option value="data">Data</option>
          <option value="devops">DevOps</option>
        </select>
      </div>

      {/* Inspect Drawer */}
      {inspecting && (
        <Card className="border-brand-400/60">
          <CardHeader className="flex flex-row items-start justify-between gap-4 border-b border-slate-200 dark:border-slate-800 pb-4">
            <div>
              <CardTitle>{inspecting.name}</CardTitle>
              <CardDescription>
                Owner: {inspecting.owner_email || '(unknown)'} · {inspecting.files.length} files
              </CardDescription>
            </div>
            <button
              type="button"
              onClick={() => setInspecting(null)}
              className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
            >
              <X className="h-4 w-4" />
            </button>
          </CardHeader>
          <CardContent className="pt-4 space-y-3">
            {inspecting.files.length === 0 ? (
              <p className="text-xs text-slate-500">This draft contains 0 files.</p>
            ) : (
              <>
                <div className="flex flex-wrap gap-1.5">
                  {inspecting.files.map((f) => (
                    <button
                      key={f.path}
                      type="button"
                      onClick={() => setSelectedFile(f.path)}
                      className={`rounded-lg px-2.5 py-1 font-mono text-xs ${
                        activeInspectFile?.path === f.path
                          ? 'bg-brand-600 text-white'
                          : 'bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300'
                      }`}
                    >
                      {f.path}
                    </button>
                  ))}
                </div>
                {activeInspectFile && (
                  <pre className="max-h-96 overflow-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 p-4 font-mono text-xs text-slate-800 dark:text-slate-200">
                    {activeInspectFile.content}
                  </pre>
                )}
              </>
            )}
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Blocks className="h-4 w-4 text-emerald-500" />
            All Platform Skills ({skills.length})
          </CardTitle>
        </CardHeader>
        <CardContent className="overflow-x-auto">
          {skills.length === 0 ? (
            <p className="text-xs text-slate-500 py-6 text-center">
              No skills found matching your criteria.
            </p>
          ) : (
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 dark:border-slate-800 text-slate-500 dark:text-slate-400 uppercase">
                <tr>
                  <th className="py-2.5 pr-4">Skill</th>
                  <th className="py-2.5 pr-4">Owner</th>
                  <th className="py-2.5 pr-4">Category / Status</th>
                  <th className="py-2.5 pr-4">Files</th>
                  <th className="py-2.5 pr-4">Updated</th>
                  <th className="py-2.5 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                {skills.map((s) => (
                  <tr key={s.id}>
                    <td className="py-3 pr-4 max-w-xs">
                      <p className="font-semibold text-slate-900 dark:text-white truncate">
                        {s.name}
                      </p>
                      <p className="text-slate-500 dark:text-slate-400 truncate">
                        {s.description}
                      </p>
                    </td>
                    <td className="py-3 pr-4">
                      <p className="font-medium">{s.owner_name || '-'}</p>
                      <p className="font-mono text-slate-500">{s.owner_email || '-'}</p>
                    </td>
                    <td className="py-3 pr-4 space-x-1.5">
                      <Badge variant="brand">{s.category}</Badge>
                      <Badge variant="neutral">{s.status}</Badge>
                    </td>
                    <td className="py-3 pr-4 font-mono">{s.files.length}</td>
                    <td className="py-3 pr-4 font-mono">{s.updated_at.slice(0, 10)}</td>
                    <td className="py-3 text-right space-x-1.5 whitespace-nowrap">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          setInspecting(s);
                          setSelectedFile(s.files[0]?.path || '');
                        }}
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Inspect
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => void handleRemove(s)}
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Remove
                      </Button>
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
