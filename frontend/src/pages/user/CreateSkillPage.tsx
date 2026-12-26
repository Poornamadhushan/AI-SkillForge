import { useEffect, useState, type FormEvent } from 'react';
import { Link, useOutletContext, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Code2,
  Database,
  FlaskConical,
  FolderKanban,
  Info,
  Rocket,
  RotateCcw,
  Shield,
  Sparkles,
} from 'lucide-react';
import type { UserOutletContext } from '../../components/layout/UserLayout';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { SkillPackagePreview } from '../../components/skills/SkillPackagePreview';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type {
  InstructionsStyle,
  SkillEvaluationReport,
  SkillFile,
  SkillGenerateRequest,
  SkillRecord,
  SkillTemplate,
  SkillUpdateRequest,
} from '../../types/api';

const templateIcons: Record<string, typeof Sparkles> = {
  code: Code2,
  book: BookOpen,
  flask: FlaskConical,
  shield: Shield,
  database: Database,
  rocket: Rocket,
  sparkles: Sparkles,
};

export function CreateSkillPage() {
  const { quota, refreshQuota, refreshSkillsCount } =
    useOutletContext<UserOutletContext>();
  const [searchParams, setSearchParams] = useSearchParams();

  const [name, setName] = useState('');
  const [category, setCategory] = useState('engineering');
  const [description, setDescription] = useState('');
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [objective, setObjective] = useState('');
  const [targetEnvironment, setTargetEnvironment] = useState('Coding Assistant / AI Agent');
  const [capabilitiesText, setCapabilitiesText] = useState('');
  const [inputRequirements, setInputRequirements] = useState('');
  const [expectedOutputFormat, setExpectedOutputFormat] = useState('');
  const [constraints, setConstraints] = useState('');
  const [securityRequirements, setSecurityRequirements] = useState('');
  const [instructionsStyle, setInstructionsStyle] =
    useState<InstructionsStyle>('step_by_step');

  const [templates, setTemplates] = useState<SkillTemplate[]>([]);
  const [generating, setGenerating] = useState(false);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [generatedSkill, setGeneratedSkill] = useState<SkillRecord | null>(null);
  const [isSaved, setIsSaved] = useState(true);
  const [lastPayload, setLastPayload] = useState<SkillGenerateRequest | null>(null);

  const [evaluationReport, setEvaluationReport] =
    useState<SkillEvaluationReport | null>(null);
  const [evaluatingLint, setEvaluatingLint] = useState(false);
  const [evaluatingAI, setEvaluatingAI] = useState(false);

  useEffect(() => {
    apiService
      .listTemplates()
      .then((items) => {
        setTemplates(items);
        const tplId = searchParams.get('template');
        if (tplId) {
          const found = items.find((t) => t.id === tplId);
          if (found) {
            applyTemplate(found);
            setSearchParams({}, { replace: true });
          }
        }
      })
      .catch(() => setTemplates([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const applyTemplate = (tpl: SkillTemplate) => {
    setName(tpl.title);
    setCategory(tpl.category);
    setDescription(tpl.description);
    setObjective(tpl.objective);
    setTargetEnvironment(tpl.target_environment);
    setCapabilitiesText(tpl.capabilities.join(', '));
    setInputRequirements(tpl.input_requirements);
    setExpectedOutputFormat(tpl.expected_output_format);
    setConstraints(tpl.constraints);
    setSecurityRequirements(tpl.security_requirements);
    setInstructionsStyle(tpl.instructions_style);
    setError(null);
    setNotice(`Loaded "${tpl.title}" template — customize the prompt below and click Generate Skill.`);
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const buildPayload = (): SkillGenerateRequest | null => {
    if (name.trim().length < 2) {
      setError('Please enter a skill name (at least 2 characters).');
      return null;
    }
    if (description.trim().length < 10) {
      setError('Please describe what your skill should do (at least 10 characters).');
      return null;
    }
    return {
      name: name.trim(),
      category: category.trim() || 'engineering',
      objective: objective.trim() || description.trim().slice(0, 300),
      description: description.trim(),
      target_environment: targetEnvironment.trim() || 'Generic AI Agent',
      capabilities: capabilitiesText
        .split(',')
        .map((c) => c.trim())
        .filter(Boolean),
      input_requirements: inputRequirements.trim(),
      expected_output_format: expectedOutputFormat.trim(),
      constraints: constraints.trim(),
      security_requirements: securityRequirements.trim(),
      instructions_style: instructionsStyle,
      save: true,
    };
  };

  const runGeneration = async (payload: SkillGenerateRequest) => {
    setGenerating(true);
    setError(null);
    setNotice(null);
    setEvaluationReport(null);
    setLastPayload(payload);

    try {
      const res = await apiService.generateSkill(payload);
      setGeneratedSkill(res.skill);
      setIsSaved(res.saved);
      setNotice(`"${res.skill.name}" is ready! Review, edit, or download the ZIP below.`);
      await Promise.all([refreshQuota(), refreshSkillsCount()]);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not generate skill right now.'));
      await refreshQuota();
    } finally {
      setGenerating(false);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const payload = buildPayload();
    if (!payload) return;
    await runGeneration(payload);
  };

  const handleUpdateSaved = async (skillId: string, payload: SkillUpdateRequest) => {
    setSaving(true);
    setError(null);
    try {
      const updated = await apiService.updateSkill(skillId, payload);
      setGeneratedSkill(updated);
      setNotice('Saved your changes.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Failed to save changes.'));
    } finally {
      setSaving(false);
    }
  };

  const handleEvaluate = async (
    includeAIReview: boolean,
    draftFiles: SkillFile[],
    draftName: string,
    draftDesc: string
  ) => {
    if (!generatedSkill) return;
    setError(null);
    if (includeAIReview) setEvaluatingAI(true);
    else setEvaluatingLint(true);
    try {
      const report = await apiService.evaluateSavedSkill(generatedSkill.id, {
        include_ai_review: includeAIReview,
        name: draftName,
        description: draftDesc,
        files: draftFiles,
      });
      setEvaluationReport(report);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Quality check failed.'));
    } finally {
      setEvaluatingLint(false);
      setEvaluatingAI(false);
    }
  };

  const handleExportZip = async () => {
    if (!generatedSkill) return;
    setExporting(true);
    setError(null);
    try {
      await apiService.downloadSkillZip(generatedSkill.id, generatedSkill.slug);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not download ZIP archive.'));
    } finally {
      setExporting(false);
    }
  };

  const inputClass =
    'w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-950 px-3.5 py-2.5 text-sm text-slate-900 dark:text-slate-100 placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20';

  return (
    <div className="space-y-8">
      {/* Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <h2 className="text-2xl sm:text-3xl font-bold tracking-tight text-slate-900 dark:text-white">
            What skill do you want to build?
          </h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Describe your workflow in plain English — or start from a template — and get a complete, ready-to-use AI agent skill package.
          </p>
        </div>

        <Link to="/app/skills" className="shrink-0">
          <Button variant="secondary">
            <FolderKanban className="h-4 w-4" />
            My Skills
          </Button>
        </Link>
      </div>

      {/* Availability Notice if Admin hasn't configured AI yet or quota exhausted */}
      {quota && !quota.generation_available && quota.unavailable_reason && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-amber-200 dark:border-amber-800/60 bg-amber-50/80 dark:bg-amber-950/30 px-4 py-3.5 text-xs text-amber-900 dark:text-amber-200">
          <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-500" />
          <span>{quota.unavailable_reason}</span>
        </div>
      )}

      {error && (
        <div className="flex items-start gap-2.5 rounded-2xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3.5 text-xs text-rose-800 dark:text-rose-200">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="rounded-2xl border border-emerald-200 dark:border-emerald-900/60 bg-emerald-50 dark:bg-emerald-950/30 px-4 py-3 text-xs font-medium text-emerald-800 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {/* Main Prompt Card */}
      <Card className="shadow-md shadow-brand-500/5">
        <CardContent className="p-6 space-y-5">
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2 space-y-1.5">
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Skill Name
                </label>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={120}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g. Pull Request Code Reviewer"
                  className={inputClass}
                />
              </div>

              <div className="space-y-1.5">
                <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                  Category
                </label>
                <select
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className={inputClass}
                >
                  <option value="engineering">Engineering</option>
                  <option value="documentation">Documentation</option>
                  <option value="testing">Testing &amp; QA</option>
                  <option value="security">Security</option>
                  <option value="data">Data &amp; SQL</option>
                  <option value="devops">DevOps &amp; Release</option>
                </select>
              </div>
            </div>

            <div className="space-y-1.5">
              <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                Describe Your Skill
              </label>
              <textarea
                required
                minLength={10}
                maxLength={3500}
                rows={5}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Tell us what this skill should accomplish, what inputs it takes, any rules it must follow, and what the final output should look like..."
                className={`${inputClass} leading-relaxed`}
              />
            </div>

            {/* Optional Advanced Options */}
            <div>
              <button
                type="button"
                onClick={() => setShowAdvanced((p) => !p)}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
              >
                {showAdvanced ? (
                  <>
                    <ChevronUp className="h-3.5 w-3.5" />
                    Hide Advanced Options
                  </>
                ) : (
                  <>
                    <ChevronDown className="h-3.5 w-3.5" />
                    Advanced Options (target assistant, inputs/outputs, rules, style)
                  </>
                )}
              </button>

              {showAdvanced && (
                <div className="mt-3 space-y-4 rounded-xl border border-slate-200/80 dark:border-slate-800/80 bg-slate-50/60 dark:bg-slate-950/60 p-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Target AI Assistant
                      </label>
                      <input
                        type="text"
                        value={targetEnvironment}
                        onChange={(e) => setTargetEnvironment(e.target.value)}
                        placeholder="e.g. Claude Code, Cursor, GitHub Copilot, Custom Agent"
                        className={inputClass}
                      />
                    </div>

                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Instruction Style
                      </label>
                      <select
                        value={instructionsStyle}
                        onChange={(e) =>
                          setInstructionsStyle(e.target.value as InstructionsStyle)
                        }
                        className={inputClass}
                      >
                        <option value="step_by_step">Step-by-Step Guide</option>
                        <option value="concise">Short &amp; Concise</option>
                        <option value="strict_spec">Detailed Checklist &amp; Rules</option>
                      </select>
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Primary Goal (Optional)
                      </label>
                      <input
                        type="text"
                        value={objective}
                        onChange={(e) => setObjective(e.target.value)}
                        placeholder="One-line outcome summary"
                        className={inputClass}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Key Capabilities (comma-separated)
                      </label>
                      <input
                        type="text"
                        value={capabilitiesText}
                        onChange={(e) => setCapabilitiesText(e.target.value)}
                        placeholder="e.g. diff review, bug finding, test suggestions"
                        className={inputClass}
                      />
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Expected Inputs
                      </label>
                      <textarea
                        rows={2}
                        value={inputRequirements}
                        onChange={(e) => setInputRequirements(e.target.value)}
                        placeholder="What files or context will the user provide?"
                        className={inputClass}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Expected Output Format
                      </label>
                      <textarea
                        rows={2}
                        value={expectedOutputFormat}
                        onChange={(e) => setExpectedOutputFormat(e.target.value)}
                        placeholder="e.g. Markdown report, checklist, code patch..."
                        className={inputClass}
                      />
                    </div>
                  </div>

                  <div className="grid gap-4 sm:grid-cols-2">
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Rules &amp; Constraints
                      </label>
                      <textarea
                        rows={2}
                        value={constraints}
                        onChange={(e) => setConstraints(e.target.value)}
                        placeholder="Things the assistant should avoid or strictly follow..."
                        className={inputClass}
                      />
                    </div>
                    <div className="space-y-1.5">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Safety Requirements
                      </label>
                      <textarea
                        rows={2}
                        value={securityRequirements}
                        onChange={(e) => setSecurityRequirements(e.target.value)}
                        placeholder="e.g. Never expose secrets, read-only actions..."
                        className={inputClass}
                      />
                    </div>
                  </div>
                </div>
              )}
            </div>

            {generating && (
              <div className="flex items-center gap-2.5 rounded-xl border border-brand-200 dark:border-brand-800/60 bg-brand-50/70 dark:bg-brand-950/30 px-4 py-3 text-xs font-medium text-brand-700 dark:text-brand-300">
                <span className="h-2 w-2 rounded-full bg-brand-500 animate-ping" />
                <span>Building your skill files (SKILL.md, README, and guides)...</span>
              </div>
            )}

            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 pt-2 border-t border-slate-100 dark:border-slate-800/80">
              <div className="text-xs text-slate-500 dark:text-slate-400">
                {quota ? (
                  <span>
                    <strong>{quota.remaining}</strong> of {quota.daily_limit} generations left today
                  </span>
                ) : (
                  <span>Ready to generate</span>
                )}
              </div>

              <div className="flex items-center gap-2.5">
                {generatedSkill && lastPayload && (
                  <Button
                    type="button"
                    variant="secondary"
                    size="lg"
                    disabled={generating || (quota ? !quota.generation_available : false)}
                    onClick={() => void runGeneration(lastPayload)}
                  >
                    <RotateCcw className="h-4 w-4" />
                    Regenerate
                  </Button>
                )}
                <Button
                  type="submit"
                  size="lg"
                  loading={generating}
                  disabled={quota ? !quota.generation_available : false}
                >
                  <Sparkles className="h-4 w-4" />
                  {generating ? 'Generating Skill...' : 'Generate Skill'}
                </Button>
              </div>
            </div>
          </form>
        </CardContent>
      </Card>

      {/* Generated Skill Package Result */}
      {generatedSkill && (
        <SkillPackagePreview
          skill={generatedSkill}
          isSaved={isSaved}
          saving={saving}
          exporting={exporting}
          regenerating={generating}
          aiReviewEnabled={quota?.ai_review_enabled ?? true}
          evaluationReport={evaluationReport}
          evaluatingLint={evaluatingLint}
          evaluatingAI={evaluatingAI}
          onUpdateSaved={handleUpdateSaved}
          onExportZip={handleExportZip}
          onRegenerate={
            lastPayload && (!quota || quota.generation_available)
              ? () => runGeneration(lastPayload)
              : undefined
          }
          onEvaluate={handleEvaluate}
        />
      )}

      {/* Quick Starter Templates Strip */}
      {templates.length > 0 && (
        <section className="space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-slate-900 dark:text-white">
                Or start from a ready-made template
              </h3>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Click any template to pre-fill the prompt above and tailor it to your team.
              </p>
            </div>
            <Link
              to="/app/templates"
              className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
            >
              View all ({templates.length})
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>

          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {templates.slice(0, 6).map((tpl) => {
              const Icon = templateIcons[tpl.icon] || Sparkles;
              return (
                <button
                  key={tpl.id}
                  type="button"
                  onClick={() => applyTemplate(tpl)}
                  className="group text-left rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-slate-900/70 p-4 shadow-sm hover:border-brand-500/60 hover:shadow-md transition-all"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-50 dark:bg-brand-950/60 text-brand-600 dark:text-brand-400">
                      <Icon className="h-4 w-4" />
                    </div>
                    <Badge variant="neutral">{tpl.category}</Badge>
                  </div>
                  <h4 className="mt-3 text-sm font-semibold text-slate-900 dark:text-white group-hover:text-brand-600 dark:group-hover:text-brand-400">
                    {tpl.title}
                  </h4>
                  <p className="mt-1 text-xs line-clamp-2 text-slate-500 dark:text-slate-400">
                    {tpl.summary}
                  </p>
                </button>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
