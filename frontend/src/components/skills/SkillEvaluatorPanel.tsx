import { CheckCircle2, ShieldCheck, Sparkles, XCircle } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import type { SkillEvaluationReport } from '../../types/api';

interface SkillEvaluatorPanelProps {
  report: SkillEvaluationReport | null;
  evaluatingLint: boolean;
  evaluatingAI: boolean;
  aiReviewEnabled?: boolean;
  onRunLint: () => Promise<void>;
  onRunAIReview: () => Promise<void>;
}

export function SkillEvaluatorPanel({
  report,
  evaluatingLint,
  evaluatingAI,
  aiReviewEnabled = true,
  onRunLint,
  onRunAIReview,
}: SkillEvaluatorPanelProps) {
  const statusVariant =
    report?.overall_status === 'pass'
      ? 'success'
      : report?.overall_status === 'needs_improvement'
        ? 'warning'
        : 'danger';

  const statusText =
    report?.overall_status === 'pass'
      ? 'Ready to Use'
      : report?.overall_status === 'needs_improvement'
        ? 'Needs Polish'
        : 'Issues Found';

  return (
    <div className="border-t border-slate-200/80 dark:border-slate-800/80 bg-slate-50/60 dark:bg-slate-950/60 p-5 space-y-4">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-brand-500" />
          <h4 className="text-sm font-semibold text-slate-900 dark:text-white">
            Quality Check
          </h4>
          {report && (
            <Badge variant={statusVariant}>
              {statusText} · {report.deterministic_score}/100
            </Badge>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            size="sm"
            variant="secondary"
            loading={evaluatingLint}
            disabled={evaluatingAI}
            onClick={() => void onRunLint()}
          >
            <ShieldCheck className="h-3.5 w-3.5" />
            Check Quality
          </Button>
          {aiReviewEnabled && (
            <Button
              size="sm"
              variant="secondary"
              loading={evaluatingAI}
              disabled={evaluatingLint}
              onClick={() => void onRunAIReview()}
            >
              <Sparkles className="h-3.5 w-3.5" />
              Get AI Suggestions
            </Button>
          )}
        </div>
      </div>

      {!report ? (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Verify your skill structure, required sections, and safety rules before downloading.
        </p>
      ) : (
        <div className="space-y-4">
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {report.checks.map((chk) => (
              <div
                key={chk.check_id}
                className="flex items-start gap-2.5 rounded-xl border border-slate-200/80 dark:border-slate-800/80 bg-white dark:bg-slate-900/60 p-3"
              >
                {chk.passed ? (
                  <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-500 mt-0.5" />
                ) : (
                  <XCircle
                    className={`h-4 w-4 shrink-0 mt-0.5 ${
                      chk.severity === 'error' ? 'text-rose-500' : 'text-amber-500'
                    }`}
                  />
                )}
                <div className="min-w-0">
                  <p className="text-xs font-semibold text-slate-900 dark:text-white">
                    {chk.label}
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                    {chk.message}
                  </p>
                </div>
              </div>
            ))}
          </div>

          {report.ai_review && (
            <div className="rounded-xl border border-brand-200/70 dark:border-brand-800/50 bg-white dark:bg-slate-900/80 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-brand-500" />
                  <span className="text-xs font-semibold text-slate-900 dark:text-white">
                    AI Quality Score &amp; Suggestions
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5 text-[11px]">
                  <Badge variant="brand">Overall {report.ai_review.overall_score}/100</Badge>
                  <Badge variant="neutral">Clarity {report.ai_review.clarity_score}</Badge>
                  <Badge variant="neutral">Reliability {report.ai_review.determinism_score}</Badge>
                  <Badge variant="neutral">Safety {report.ai_review.safety_score}</Badge>
                  <Badge variant="neutral">Testability {report.ai_review.testability_score}</Badge>
                </div>
              </div>

              <div className="grid gap-3 md:grid-cols-3 text-xs">
                <div>
                  <p className="font-semibold text-emerald-600 dark:text-emerald-400 mb-1">
                    What Looks Good
                  </p>
                  <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                    {report.ai_review.strengths.map((s, idx) => (
                      <li key={idx}>{s}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-amber-600 dark:text-amber-400 mb-1">
                    Gaps Found
                  </p>
                  <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                    {report.ai_review.issues.length ? (
                      report.ai_review.issues.map((i, idx) => <li key={idx}>{i}</li>)
                    ) : (
                      <li>No major gaps found.</li>
                    )}
                  </ul>
                </div>
                <div>
                  <p className="font-semibold text-brand-600 dark:text-brand-400 mb-1">
                    Suggested Improvements
                  </p>
                  <ul className="list-disc pl-4 space-y-1 text-slate-600 dark:text-slate-300">
                    {report.ai_review.recommendations.map((r, idx) => (
                      <li key={idx}>{r}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
