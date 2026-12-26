import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useOutletContext, useParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Trash2 } from 'lucide-react';
import type { UserOutletContext } from '../../components/layout/UserLayout';
import { Button } from '../../components/ui/Button';
import { SkillPackagePreview } from '../../components/skills/SkillPackagePreview';
import { apiService, extractApiErrorMessage } from '../../services/api';
import type {
  SkillEvaluationReport,
  SkillFile,
  SkillRecord,
  SkillUpdateRequest,
} from '../../types/api';

export function SkillDetailPage() {
  const { skillId } = useParams<{ skillId: string }>();
  const navigate = useNavigate();
  const { quota, refreshSkillsCount } = useOutletContext<UserOutletContext>();

  const [skill, setSkill] = useState<SkillRecord | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [exporting, setExporting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [evaluationReport, setEvaluationReport] =
    useState<SkillEvaluationReport | null>(null);
  const [evaluatingLint, setEvaluatingLint] = useState(false);
  const [evaluatingAI, setEvaluatingAI] = useState(false);

  const loadSkill = useCallback(async () => {
    if (!skillId) return;
    setLoading(true);
    setError(null);
    try {
      const data = await apiService.getSkill(skillId);
      setSkill(data);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not load skill.'));
    } finally {
      setLoading(false);
    }
  }, [skillId]);

  useEffect(() => {
    void loadSkill();
  }, [loadSkill]);

  const handleUpdate = async (id: string, payload: SkillUpdateRequest) => {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await apiService.updateSkill(id, payload);
      setSkill(updated);
      setNotice('Changes saved.');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not save changes.'));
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
    if (!skill) return;
    setError(null);
    if (includeAIReview) setEvaluatingAI(true);
    else setEvaluatingLint(true);
    try {
      const report = await apiService.evaluateSavedSkill(skill.id, {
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

  const handleExport = async () => {
    if (!skill) return;
    setExporting(true);
    setError(null);
    try {
      await apiService.downloadSkillZip(skill.id, skill.slug);
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not download ZIP archive.'));
    } finally {
      setExporting(false);
    }
  };

  const handleDelete = async () => {
    if (!skill) return;
    try {
      await apiService.deleteSkill(skill.id);
      await refreshSkillsCount();
      navigate('/app/skills');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not delete skill.'));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-3">
        <Link
          to="/app/skills"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 dark:text-slate-300 hover:text-brand-600 dark:hover:text-brand-400"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to My Skills
        </Link>

        {skill && (
          <Button size="sm" variant="ghost" onClick={() => void handleDelete()}>
            <Trash2 className="h-3.5 w-3.5 text-rose-500" />
            <span className="text-rose-600 dark:text-rose-400">Delete Skill</span>
          </Button>
        )}
      </div>

      {error && (
        <div className="flex items-start gap-2.5 rounded-xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 px-4 py-3 text-xs text-rose-800 dark:text-rose-200">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
          <span>{error}</span>
        </div>
      )}

      {notice && (
        <div className="rounded-xl border border-emerald-200 dark:border-emerald-900/60 bg-emerald-50 dark:bg-emerald-950/30 px-4 py-2.5 text-xs font-medium text-emerald-800 dark:text-emerald-200">
          {notice}
        </div>
      )}

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">Loading skill package...</div>
      ) : (
        skill && (
          <SkillPackagePreview
            skill={skill}
            isSaved={true}
            saving={saving}
            exporting={exporting}
            aiReviewEnabled={quota?.ai_review_enabled ?? true}
            evaluationReport={evaluationReport}
            evaluatingLint={evaluatingLint}
            evaluatingAI={evaluatingAI}
            onUpdateSaved={handleUpdate}
            onExportZip={handleExport}
            onEvaluate={handleEvaluate}
          />
        )
      )}
    </div>
  );
}
