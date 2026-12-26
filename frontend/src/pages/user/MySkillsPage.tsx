import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import { Link, useNavigate, useOutletContext } from 'react-router-dom';
import {
  AlertCircle,
  Download,
  FilePlus2,
  FolderOpen,
  Search,
  Sparkles,
  Trash2,
} from 'lucide-react';
import type { UserOutletContext } from '../../components/layout/UserLayout';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { SkillRecord } from '../../types/api';

const CATEGORIES = [
  { id: 'all', label: 'All Categories' },
  { id: 'engineering', label: 'Engineering' },
  { id: 'documentation', label: 'Documentation' },
  { id: 'testing', label: 'Testing & QA' },
  { id: 'security', label: 'Security' },
  { id: 'data', label: 'Data & SQL' },
  { id: 'devops', label: 'DevOps & Release' },
];

export function MySkillsPage() {
  const navigate = useNavigate();
  const { refreshSkillsCount } = useOutletContext<UserOutletContext>();

  const [skills, setSkills] = useState<SkillRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('all');
  const [statusFilter, setStatusFilter] = useState('all');

  const [showManualModal, setShowManualModal] = useState(false);
  const [draftName, setDraftName] = useState('');
  const [draftCategory, setDraftCategory] = useState('engineering');
  const [draftDescription, setDraftDescription] = useState('');
  const [creatingDraft, setCreatingDraft] = useState(false);

  const loadSkills = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const items = await apiService.listMySkills();
      setSkills(items);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load your skills.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadSkills();
  }, [loadSkills]);

  const filteredSkills = useMemo(() => {
    const q = search.trim().toLowerCase();
    return skills.filter((s) => {
      if (categoryFilter !== 'all' && s.category.toLowerCase() !== categoryFilter) {
        return false;
      }
      if (statusFilter !== 'all' && s.status.toLowerCase() !== statusFilter) {
        return false;
      }
      if (q) {
        const hay = `${s.name} ${s.description} ${s.category} ${s.slug}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [skills, search, categoryFilter, statusFilter]);

  const handleDelete = async (skill: SkillRecord) => {
    setError(null);
    try {
      await apiService.deleteSkill(skill.id);
      setSkills((prev) => prev.filter((item) => item.id !== skill.id));
      await refreshSkillsCount();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not delete skill.'));
    }
  };

  const handleExport = async (skill: SkillRecord) => {
    setError(null);
    try {
      await apiService.downloadSkillZip(skill.id, skill.slug);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not download ZIP archive.'));
    }
  };

  const handleCreateBlank = async (e: FormEvent) => {
    e.preventDefault();
    if (!draftName.trim() || !draftDescription.trim()) return;
    setCreatingDraft(true);
    setError(null);
    try {
      const slug = draftName
        .trim()
        .toLowerCase()
        .replace(/[^a-z0-9]+/g, '-')
        .replace(/^-|-$/g, '') || 'custom-skill';
      const created = await apiService.createSkill({
        name: draftName.trim(),
        category: draftCategory,
        description: draftDescription.trim(),
        status: 'draft',
        files: [
          {
            path: 'SKILL.md',
            language: 'markdown',
            description: 'Primary skill instructions',
            content: `---\nname: ${slug}\ndescription: ${draftDescription.trim()}\n---\n# ${draftName.trim()}\n\n## Purpose\n${draftDescription.trim()}\n\n## Activation Conditions\nUse when...\n\n## Required Inputs\n- \n\n## Expected Outputs\n- \n\n## Instructions\n1. \n\n## Workflow\n1. \n\n## Constraints\n- \n\n## Error Handling\n- \n\n## Safety Guardrails\n- \n\n## Verification Criteria\n- \n`,
          },
          {
            path: 'README.md',
            language: 'markdown',
            description: 'Overview and usage guide',
            content: `# ${draftName.trim()}\n\n${draftDescription.trim()}\n`,
          },
        ],
      });
      await refreshSkillsCount();
      setShowManualModal(false);
      navigate(`/app/skills/${created.id}`);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not create skill draft.'));
    } finally {
      setCreatingDraft(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            My Skills
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Browse, edit, quality-check, and download your saved AI skill packages.
          </p>
        </div>

        <div className="flex items-center gap-2.5">
          <Button variant="secondary" onClick={() => setShowManualModal((p) => !p)}>
            <FilePlus2 className="h-4 w-4" />
            Write Manually
          </Button>
          <Link to="/app">
            <Button>
              <Sparkles className="h-4 w-4" />
              New AI Skill
            </Button>
          </Link>
        </div>
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3 text-xs text-rose-800 dark:text-rose-200">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
          <span>{error}</span>
        </div>
      )}

      {/* Optional Manual Blank Skill Drawer */}
      {showManualModal && (
        <Card>
          <CardContent className="p-5">
            <form onSubmit={handleCreateBlank} className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                  Start a Manual Skill Package
                </h3>
                <button
                  type="button"
                  onClick={() => setShowManualModal(false)}
                  className="text-xs text-slate-400 hover:text-slate-600"
                >
                  Cancel
                </button>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                <input
                  type="text"
                  required
                  minLength={2}
                  value={draftName}
                  onChange={(e) => setDraftName(e.target.value)}
                  placeholder="Skill Name (e.g. Onboarding Guide)"
                  className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-sm"
                />
                <select
                  value={draftCategory}
                  onChange={(e) => setDraftCategory(e.target.value)}
                  className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-sm"
                >
                  {CATEGORIES.filter((c) => c.id !== 'all').map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </div>
              <textarea
                required
                minLength={4}
                rows={2}
                value={draftDescription}
                onChange={(e) => setDraftDescription(e.target.value)}
                placeholder="Short summary of what this skill does..."
                className="w-full rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <div className="flex justify-end">
                <Button type="submit" size="sm" loading={creatingDraft}>
                  Create &amp; Open Editor
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      {/* Search & Filters */}
      <div className="flex flex-col md:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search your skills by name or description..."
            className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          />
        </div>

        <select
          value={categoryFilter}
          onChange={(e) => setCategoryFilter(e.target.value)}
          aria-label="Filter by category"
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c.id} value={c.id}>
              {c.label}
            </option>
          ))}
        </select>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          aria-label="Filter by status"
          className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 px-3.5 py-2 text-sm"
        >
          <option value="all">All Statuses</option>
          <option value="generated">Generated</option>
          <option value="edited">Edited</option>
          <option value="draft">Draft</option>
        </select>
      </div>

      {/* Skills Grid */}
      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">Loading your skills...</div>
      ) : skills.length === 0 ? (
        <Card>
          <CardContent className="py-14 text-center space-y-4">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50 dark:bg-brand-950/60 text-brand-600 dark:text-brand-400">
              <FolderOpen className="h-6 w-6" />
            </div>
            <div className="space-y-1">
              <h3 className="text-base font-semibold text-slate-900 dark:text-white">
                Your skill library is empty
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
                Generate your first AI skill package from a prompt or starter template, or write one manually.
              </p>
            </div>
            <div className="flex justify-center gap-2.5">
              <Link to="/app">
                <Button>
                  <Sparkles className="h-4 w-4" />
                  Create a Skill
                </Button>
              </Link>
              <Link to="/app/templates">
                <Button variant="secondary">Browse Templates</Button>
              </Link>
            </div>
          </CardContent>
        </Card>
      ) : filteredSkills.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500">
            No skills match your current search or filter.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filteredSkills.map((skill) => (
            <Card
              key={skill.id}
              className="flex flex-col justify-between p-5 hover:border-brand-500/50 transition-all"
            >
              <div className="space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <Badge variant="brand">{skill.category}</Badge>
                  <Badge
                    variant={
                      skill.status === 'generated'
                        ? 'success'
                        : skill.status === 'edited'
                          ? 'brand'
                          : 'neutral'
                    }
                  >
                    {skill.status}
                  </Badge>
                </div>

                <Link
                  to={`/app/skills/${skill.id}`}
                  className="block text-base font-semibold text-slate-900 dark:text-white hover:text-brand-600 dark:hover:text-brand-400"
                >
                  {skill.name}
                </Link>

                <p className="text-xs leading-relaxed line-clamp-3 text-slate-600 dark:text-slate-400">
                  {skill.description}
                </p>
              </div>

              <div className="mt-5 pt-3 border-t border-slate-100 dark:border-slate-800/80 flex items-center justify-between gap-2">
                <span className="text-[11px] text-slate-400">
                  {skill.files.length} {skill.files.length === 1 ? 'file' : 'files'} ·{' '}
                  {skill.updated_at.slice(0, 10)}
                </span>

                <div className="flex items-center gap-1">
                  <Link to={`/app/skills/${skill.id}`}>
                    <Button size="sm" variant="secondary">
                      Open
                    </Button>
                  </Link>
                  {skill.files.length > 0 && (
                    <button
                      type="button"
                      onClick={() => void handleExport(skill)}
                      title="Download ZIP"
                      aria-label={`Download ${skill.name} ZIP`}
                      className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-500 hover:bg-slate-100 hover:text-brand-600 dark:hover:bg-slate-800 dark:hover:text-brand-400"
                    >
                      <Download className="h-4 w-4" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => void handleDelete(skill)}
                    title="Delete skill"
                    aria-label={`Delete ${skill.name}`}
                    className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
