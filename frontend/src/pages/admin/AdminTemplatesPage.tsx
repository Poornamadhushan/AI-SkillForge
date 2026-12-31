import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { Edit3, Eye, EyeOff, LayoutGrid, Plus, Trash2 } from 'lucide-react';
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../../components/ui/Card';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type { InstructionsStyle, SkillTemplate } from '../../types/api';

const emptyForm = {
  title: '',
  category: 'engineering',
  icon: 'sparkles',
  summary: '',
  description: '',
  objective: '',
  target_environment: 'Coding Assistant / AI Agent',
  capabilitiesText: '',
  input_requirements: '',
  expected_output_format: '',
  constraints: '',
  security_requirements: '',
  instructions_style: 'step_by_step' as InstructionsStyle,
  is_active: true,
  sort_order: 100,
};

export function AdminTemplatesPage() {
  const [templates, setTemplates] = useState<SkillTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const loadTemplates = useCallback(async () => {
    setLoading(true);
    try {
      const rows = await apiService.listAdminTemplates();
      setTemplates(rows);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to load starter templates.'));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadTemplates();
  }, [loadTemplates]);

  const openCreate = () => {
    setEditingId(null);
    setForm(emptyForm);
    setShowForm(true);
  };

  const openEdit = (tpl: SkillTemplate) => {
    setEditingId(tpl.id);
    setForm({
      title: tpl.title,
      category: tpl.category,
      icon: tpl.icon,
      summary: tpl.summary,
      description: tpl.description,
      objective: tpl.objective,
      target_environment: tpl.target_environment,
      capabilitiesText: tpl.capabilities.join(', '),
      input_requirements: tpl.input_requirements,
      expected_output_format: tpl.expected_output_format,
      constraints: tpl.constraints,
      security_requirements: tpl.security_requirements,
      instructions_style: tpl.instructions_style,
      is_active: tpl.is_active,
      sort_order: tpl.sort_order,
    });
    setShowForm(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    const payload = {
      title: form.title.trim(),
      category: form.category,
      icon: form.icon,
      summary: form.summary.trim(),
      description: form.description.trim(),
      objective: form.objective.trim(),
      target_environment: form.target_environment.trim() || 'Generic AI Agent',
      capabilities: form.capabilitiesText
        .split(',')
        .map((c) => c.trim())
        .filter(Boolean),
      input_requirements: form.input_requirements.trim(),
      expected_output_format: form.expected_output_format.trim(),
      constraints: form.constraints.trim(),
      security_requirements: form.security_requirements.trim(),
      instructions_style: form.instructions_style,
      is_active: form.is_active,
      sort_order: Number(form.sort_order) || 100,
    };

    try {
      if (editingId) {
        await apiService.updateAdminTemplate(editingId, payload);
        setNotice(`Updated template "${payload.title}".`);
      } else {
        await apiService.createAdminTemplate(payload);
        setNotice(`Created template "${payload.title}".`);
      }
      setShowForm(false);
      await loadTemplates();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to save template.'));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleVisibility = async (tpl: SkillTemplate) => {
    try {
      await apiService.updateAdminTemplate(tpl.id, { is_active: !tpl.is_active });
      await loadTemplates();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to update template visibility.'));
    }
  };

  const handleDelete = async (tpl: SkillTemplate) => {
    try {
      await apiService.deleteAdminTemplate(tpl.id);
      setNotice(`Deleted template "${tpl.title}".`);
      await loadTemplates();
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to delete template.'));
    }
  };

  const inputClass =
    'w-full rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3 py-2 text-sm';

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Starter Templates
          </h2>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Curate the ready-made skill blueprints shown to users on Create a Skill and Templates.
          </p>
        </div>
        <Button onClick={openCreate}>
          <Plus className="h-4 w-4" />
          New Template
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

      {showForm && (
        <Card>
          <CardHeader>
            <CardTitle>{editingId ? 'Edit Starter Template' : 'Create Starter Template'}</CardTitle>
            <CardDescription>
              Users can pick this template to pre-fill the skill generator.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSubmit} className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-4">
                <div className="sm:col-span-2 space-y-1">
                  <label className="text-xs font-medium">Title</label>
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={form.title}
                    onChange={(e) => setForm((p) => ({ ...p, title: e.target.value }))}
                    placeholder="e.g. Code Reviewer"
                    className={inputClass}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium">Category</label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm((p) => ({ ...p, category: e.target.value }))}
                    className={inputClass}
                  >
                    <option value="engineering">Engineering</option>
                    <option value="documentation">Documentation</option>
                    <option value="testing">Testing</option>
                    <option value="security">Security</option>
                    <option value="data">Data</option>
                    <option value="devops">DevOps</option>
                  </select>
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium">Icon / Order</label>
                  <div className="flex gap-2">
                    <select
                      value={form.icon}
                      onChange={(e) => setForm((p) => ({ ...p, icon: e.target.value }))}
                      className={inputClass}
                    >
                      <option value="sparkles">Sparkles</option>
                      <option value="code">Code</option>
                      <option value="book">Book</option>
                      <option value="flask">Flask</option>
                      <option value="shield">Shield</option>
                      <option value="database">Database</option>
                      <option value="rocket">Rocket</option>
                    </select>
                    <input
                      type="text"
                      inputMode="numeric"
                      pattern="[0-9]*"
                      value={form.sort_order === 0 ? '' : String(form.sort_order)}
                      placeholder="0"
                      onChange={(e) => {
                        const cleaned = e.target.value.replace(/\D/g, '').replace(/^0+(?=\d)/, '');
                        setForm((p) => ({ ...p, sort_order: cleaned === '' ? 0 : Number(cleaned) }));
                      }}
                      className="w-20 rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-2 py-2 text-sm font-mono tabular-nums"
                    />
                  </div>
                </div>
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium">Short Card Summary</label>
                <input
                  type="text"
                  required
                  minLength={4}
                  value={form.summary}
                  onChange={(e) => setForm((p) => ({ ...p, summary: e.target.value }))}
                  placeholder="One-sentence summary shown on template cards..."
                  className={inputClass}
                />
              </div>

              <div className="space-y-1">
                <label className="text-xs font-medium">Pre-filled Prompt Description</label>
                <textarea
                  required
                  minLength={10}
                  rows={3}
                  value={form.description}
                  onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
                  placeholder="Detailed skill prompt pre-filled when a user picks this template..."
                  className={inputClass}
                />
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                <div className="space-y-1">
                  <label className="text-xs font-medium">Target Assistant</label>
                  <input
                    type="text"
                    value={form.target_environment}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, target_environment: e.target.value }))
                    }
                    className={inputClass}
                  />
                </div>
                <div className="space-y-1">
                  <label className="text-xs font-medium">Capabilities (comma-separated)</label>
                  <input
                    type="text"
                    value={form.capabilitiesText}
                    onChange={(e) =>
                      setForm((p) => ({ ...p, capabilitiesText: e.target.value }))
                    }
                    className={inputClass}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between pt-2">
                <label className="inline-flex items-center gap-2 text-xs">
                  <input
                    type="checkbox"
                    checked={form.is_active}
                    onChange={(e) => setForm((p) => ({ ...p, is_active: e.target.checked }))}
                  />
                  <span>Visible to users</span>
                </label>

                <div className="flex gap-2">
                  <Button type="button" variant="secondary" onClick={() => setShowForm(false)}>
                    Cancel
                  </Button>
                  <Button type="submit" loading={saving}>
                    Save Template
                  </Button>
                </div>
              </div>
            </form>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <LayoutGrid className="h-4 w-4 text-brand-500" />
            Configured Templates ({templates.length})
          </CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <p className="text-xs text-slate-500 py-6 text-center">Loading templates...</p>
          ) : (
            <div className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {templates.map((tpl) => (
                <div
                  key={tpl.id}
                  className="py-3.5 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-sm text-slate-900 dark:text-white">
                        {tpl.title}
                      </span>
                      <Badge variant="brand">{tpl.category}</Badge>
                      <Badge variant={tpl.is_active ? 'success' : 'neutral'}>
                        {tpl.is_active ? 'Visible' : 'Hidden'}
                      </Badge>
                      <span className="text-[11px] font-mono text-slate-400">
                        order #{tpl.sort_order}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {tpl.summary}
                    </p>
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => void handleToggleVisibility(tpl)}
                    >
                      {tpl.is_active ? (
                        <>
                          <EyeOff className="h-3.5 w-3.5" />
                          Hide
                        </>
                      ) : (
                        <>
                          <Eye className="h-3.5 w-3.5" />
                          Show
                        </>
                      )}
                    </Button>
                    <Button size="sm" variant="secondary" onClick={() => openEdit(tpl)}>
                      <Edit3 className="h-3.5 w-3.5" />
                      Edit
                    </Button>
                    <Button size="sm" variant="danger" onClick={() => void handleDelete(tpl)}>
                      <Trash2 className="h-3.5 w-3.5" />
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
