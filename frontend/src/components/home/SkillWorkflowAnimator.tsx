import { useEffect, useRef, useState } from 'react';
import {
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  FileCode2,
  FileText,
  FolderArchive,
  GitBranch,
  Pause,
  Play,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Wand2,
} from 'lucide-react';

interface SignalItem {
  id: string;
  tag: string;
  tagColor: string;
  author: string;
  meta: string;
  summary: string;
  chip: string;
  time: string;
  icon: typeof Wand2;
}

interface WorkflowStep {
  number: string;
  title: string;
  description: string;
  activeInputs: number[];
  activeHubs: ('upper' | 'lower')[];
  activeOutputs: number[];
}

const SIGNALS: SignalItem[] = [
  {
    id: 'prompt',
    tag: 'PROMPT',
    tagColor: 'text-brand-600 dark:text-brand-400',
    author: 'Plain-English Goal',
    meta: 'studio/new-skill · user intent',
    summary: 'Review pull requests for logic bugs, security risks, and edge cases',
    chip: 'goal-brief.md',
    time: '01',
    icon: Wand2,
  },
  {
    id: 'blueprint',
    tag: 'BLUEPRINT',
    tagColor: 'text-sky-600 dark:text-sky-400',
    author: 'Starter Template',
    meta: 'templates/engineering · proven layout',
    summary: 'Applies activation rules, step-by-step workflow, and section order',
    chip: 'code-reviewer.tpl',
    time: '02',
    icon: FileText,
  },
  {
    id: 'examples',
    tag: 'EXAMPLES',
    tagColor: 'text-emerald-600 dark:text-emerald-400',
    author: 'Output Format & Guides',
    meta: 'references/ + examples/ · structured output',
    summary: 'Groups findings by Critical, Warning, and Suggestion with line fixes',
    chip: 'pr-walkthrough.md',
    time: '03',
    icon: FileCode2,
  },
  {
    id: 'guardrails',
    tag: 'QUALITY',
    tagColor: 'text-violet-600 dark:text-violet-400',
    author: 'Safety & Quality Check',
    meta: 'built-in evaluator · 98/100 score',
    summary: 'Verifies YAML frontmatter, clear scope boundaries, and safe review rules',
    chip: 'quality-98.json',
    time: '04',
    icon: ShieldCheck,
  },
];

const WORKFLOW_STEPS: WorkflowStep[] = [
  {
    number: '01',
    title: 'Describe your workflow in plain English',
    description:
      'Write a short goal for what your AI assistant should do. SkillForge captures intent, inputs, and constraints without complex prompt syntax.',
    activeInputs: [0],
    activeHubs: ['upper'],
    activeOutputs: [0],
  },
  {
    number: '02',
    title: 'Map onto a proven Starter Blueprint',
    description:
      'Your prompt merges with a battle-tested skill template so activation triggers, instructions, and workflow stages stay clean and consistent.',
    activeInputs: [0, 1],
    activeHubs: ['upper'],
    activeOutputs: [0],
  },
  {
    number: '03',
    title: 'Link reference guides and concrete examples',
    description:
      'Supporting reference docs and realistic input/output examples are organized into a multi-file package automatically.',
    activeInputs: [1, 2],
    activeHubs: ['lower'],
    activeOutputs: [1],
  },
  {
    number: '04',
    title: 'Verify quality score and safety guardrails',
    description:
      'Built-in quality checks validate frontmatter, clarity, and safe operating boundaries before you save or share.',
    activeInputs: [0, 3],
    activeHubs: ['upper', 'lower'],
    activeOutputs: [0, 1],
  },
  {
    number: '05',
    title: 'Export a ready-to-use ZIP skill package',
    description:
      'One idea becomes a complete, editable skill bundle (SKILL.md, README, references, and examples) ready for your favorite AI coding assistant.',
    activeInputs: [0, 1, 2, 3],
    activeHubs: ['upper', 'lower'],
    activeOutputs: [0, 1],
  },
];

export function SkillWorkflowAnimator() {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [stepIndex, setStepIndex] = useState(0);
  const [isInView, setIsInView] = useState(false);
  const [userPaused, setUserPaused] = useState(false);

  useEffect(() => {
    const prefersReduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced) {
      setUserPaused(true);
    }

    const node = containerRef.current;
    if (!node) return;

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          setIsInView(entry.isIntersecting);
        });
      },
      { threshold: 0.25 }
    );

    observer.observe(node);
    return () => observer.disconnect();
  }, []);

  const isPlaying = isInView && !userPaused;

  useEffect(() => {
    if (!isPlaying) return;
    const timer = window.setInterval(() => {
      setStepIndex((prev) => (prev + 1) % WORKFLOW_STEPS.length);
    }, 3400);
    return () => window.clearInterval(timer);
  }, [isPlaying]);

  const current = WORKFLOW_STEPS[stepIndex];

  const handleTogglePlay = () => {
    setUserPaused((prev) => !prev);
  };

  const handleReplay = () => {
    setStepIndex(0);
    setUserPaused(false);
  };

  const handleNext = () => {
    setStepIndex((prev) => (prev + 1) % WORKFLOW_STEPS.length);
  };

  const isInputActive = (idx: number) => current.activeInputs.includes(idx);
  const isInputVisited = (idx: number) => idx <= stepIndex || stepIndex === WORKFLOW_STEPS.length - 1;
  const isUpperHubActive = current.activeHubs.includes('upper');
  const isLowerHubActive = current.activeHubs.includes('lower');
  const isOutputActive = (idx: number) => current.activeOutputs.includes(idx);

  return (
    <div
      ref={containerRef}
      className="sf-surface-card relative overflow-hidden rounded-3xl border border-slate-200/85 dark:border-white/10"
      aria-label="Interactive AI Skill synthesis workflow simulation"
    >
      {/* Subtle internal ambient glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -right-24 top-1/3 h-72 w-72 rounded-full bg-brand-500/10 dark:bg-brand-500/15 blur-3xl"
      />
      <div
        aria-hidden="true"
        className="pointer-events-none absolute left-1/3 -bottom-24 h-64 w-64 rounded-full bg-sky-400/10 dark:bg-sky-400/10 blur-3xl"
      />

      {/* Top Window Chrome Bar */}
      <div className="relative z-10 flex items-center justify-between gap-2 border-b border-slate-200/80 dark:border-white/10 bg-white/60 dark:bg-white/[0.02] px-4 py-3 sm:px-7 sm:py-3.5">
        <div className="flex items-center gap-2 sm:gap-2.5 min-w-0">
          <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-500/10 dark:bg-brand-400/15 text-brand-600 dark:text-brand-300">
            <Sparkles className="h-3.5 w-3.5" />
          </span>
          <span className="font-display text-sm sm:text-base font-bold tracking-tight text-slate-900 dark:text-white truncate">
            Skill synthesis
          </span>
          <span className="hidden sm:inline font-mono text-[11px] sm:text-xs text-slate-400 dark:text-slate-500 shrink-0">
            Illustrative demo
          </span>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleTogglePlay}
            aria-label={userPaused ? 'Play workflow animation' : 'Pause workflow animation'}
            title={userPaused ? 'Play animation' : 'Pause animation'}
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 text-slate-600 dark:text-slate-300 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-500/40 hover:text-brand-600 dark:hover:text-brand-300"
          >
            {userPaused ? <Play className="h-3.5 w-3.5 ml-0.5" /> : <Pause className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={handleReplay}
            aria-label="Replay workflow animation from step 1"
            title="Replay from start"
            className="inline-flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/85 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/90 text-slate-600 dark:text-slate-300 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-500/40 hover:text-brand-600 dark:hover:text-brand-300"
          >
            <RotateCcw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {/* Main 3-Column Synthesis Graph Canvas */}
      <div className="relative z-10 px-4 py-6 sm:px-7 sm:py-8">
        <div className="grid gap-6 lg:grid-cols-[1.06fr_132px_1.12fr] lg:gap-0 lg:items-stretch">
          {/* Left Column: 4 Incoming Workflow Signal Cards */}
          <div className="min-w-0 flex flex-col justify-between gap-3 lg:h-[432px]">
            {SIGNALS.map((signal, idx) => {
              const Icon = signal.icon;
              const active = isInputActive(idx);
              const visited = isInputVisited(idx);
              return (
                <button
                  key={signal.id}
                  type="button"
                  onClick={() => setStepIndex(idx)}
                  className={`group w-full text-left rounded-2xl border px-4 py-3 transition-all duration-300 ${
                    active
                      ? 'border-brand-500/60 dark:border-brand-400/60 bg-white dark:bg-[#111a2f] shadow-[0_12px_30px_-10px_rgba(79,70,229,0.22)] -translate-y-0.5'
                      : visited
                        ? 'border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#0d1424]/85 hover:border-brand-400/40'
                        : 'border-slate-200/60 dark:border-white/[0.06] bg-white/60 dark:bg-[#0d1424]/45 opacity-70 hover:opacity-95'
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-2 min-w-0">
                      <span
                        className={`inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full ${
                          active
                            ? 'bg-brand-600 text-white'
                            : 'bg-slate-100 dark:bg-white/[0.07] text-slate-600 dark:text-slate-300'
                        }`}
                      >
                        <Icon className="h-3 w-3" />
                      </span>
                      <span className={`font-mono text-[10px] font-bold tracking-wider ${signal.tagColor}`}>
                        {signal.tag}
                      </span>
                      <span className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                        {signal.author}
                      </span>
                    </div>

                    <span className="inline-flex items-center gap-1 shrink-0 font-mono text-[11px] text-slate-400 dark:text-slate-500">
                      <CheckCircle2
                        className={`h-3.5 w-3.5 transition-colors ${
                          visited ? 'text-emerald-500' : 'text-slate-300 dark:text-slate-700'
                        }`}
                      />
                      {signal.time}
                    </span>
                  </div>

                  <div className="mt-1 flex flex-wrap sm:flex-nowrap items-end justify-between gap-2">
                    <div className="min-w-0">
                      <p className="truncate font-mono text-[10px] text-slate-400 dark:text-slate-500">
                        {signal.meta}
                      </p>
                      <p className="mt-0.5 truncate text-xs font-medium text-slate-700 dark:text-slate-200">
                        {signal.summary}
                      </p>
                    </div>

                    <span className="shrink-0 inline-flex items-center gap-1 rounded-full border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-white/[0.04] px-2.5 py-0.5 font-mono text-[10px] text-slate-500 dark:text-slate-400">
                      {signal.chip}
                    </span>
                  </div>
                </button>
              );
            })}
          </div>

          {/* Mobile/Tablet Compact Synthesis Connector (< lg) */}
          <div className="flex lg:hidden items-center justify-center py-1">
            <div className="inline-flex items-center gap-2 rounded-full border border-brand-300/60 dark:border-brand-500/30 bg-brand-50/80 dark:bg-brand-500/10 px-3.5 py-1.5 text-xs font-medium text-brand-700 dark:text-brand-300">
              <Sparkles className="h-3.5 w-3.5 animate-pulse" />
              <span>Synthesizing into structured skill package</span>
            </div>
          </div>

          {/* Desktop Center Column: Curved Bezier SVG + Circular Forged Spark Hubs */}
          <div className="relative hidden lg:block h-[432px] w-full select-none" aria-hidden="true">
            <svg
              viewBox="0 0 132 432"
              preserveAspectRatio="none"
              className="h-full w-full overflow-visible"
              fill="none"
            >
              {/* Base subtle guide curves */}
              <path
                d="M 0 50 C 38 50, 34 134, 66 134"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />
              <path
                d="M 0 158 C 36 158, 36 134, 66 134"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />
              <path
                d="M 0 158 C 34 158, 40 298, 66 298"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
                strokeDasharray="4 6"
              />
              <path
                d="M 0 274 C 36 274, 36 298, 66 298"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />
              <path
                d="M 0 382 C 38 382, 36 298, 66 298"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />
              <path
                d="M 66 298 L 66 134"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
                strokeDasharray="4 6"
              />
              <path
                d="M 66 134 L 132 134"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />
              <path
                d="M 66 298 L 132 298"
                stroke="currentColor"
                className="text-slate-200 dark:text-slate-800"
                strokeWidth="1.5"
              />

              {/* Active animated indigo streams */}
              {isInputActive(0) && (
                <path
                  d="M 0 50 C 38 50, 34 134, 66 134"
                  stroke="#6366F1"
                  strokeWidth="2"
                  className="sf-dash-flow"
                />
              )}
              {isInputActive(1) && (
                <>
                  <path
                    d="M 0 158 C 36 158, 36 134, 66 134"
                    stroke="#6366F1"
                    strokeWidth="2"
                    className="sf-dash-flow"
                  />
                  <path
                    d="M 0 158 C 34 158, 40 298, 66 298"
                    stroke="#818CF8"
                    strokeWidth="1.75"
                    className="sf-dash-flow"
                  />
                </>
              )}
              {isInputActive(2) && (
                <path
                  d="M 0 274 C 36 274, 36 298, 66 298"
                  stroke="#6366F1"
                  strokeWidth="2"
                  className="sf-dash-flow"
                />
              )}
              {isInputActive(3) && (
                <>
                  <path
                    d="M 0 382 C 38 382, 36 298, 66 298"
                    stroke="#6366F1"
                    strokeWidth="2"
                    className="sf-dash-flow"
                  />
                  <path
                    d="M 66 298 L 66 134"
                    stroke="#818CF8"
                    strokeWidth="1.75"
                    className="sf-dash-flow"
                  />
                </>
              )}

              {isUpperHubActive && (
                <path
                  d="M 66 134 L 132 134"
                  stroke="#6366F1"
                  strokeWidth="2.2"
                  className="sf-dash-flow"
                />
              )}
              {isLowerHubActive && (
                <path
                  d="M 66 298 L 132 298"
                  stroke="#6366F1"
                  strokeWidth="2.2"
                  className="sf-dash-flow"
                />
              )}
            </svg>

            {/* Upper Circular Forged Spark Hub (y = 134 / 432 = 31.02%) */}
            <div
              style={{ top: '31.02%' }}
              className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2"
            >
              <div className="relative flex h-10 w-10 items-center justify-center">
                {isUpperHubActive && (
                  <span className="sf-pulse-ring absolute inset-0 rounded-full bg-brand-500/35" />
                )}
                <span
                  className={`relative inline-flex h-10 w-10 items-center justify-center rounded-full border transition-all duration-300 ${
                    isUpperHubActive
                      ? 'border-brand-400/70 bg-white dark:bg-[#131d36] text-brand-600 dark:text-brand-300 shadow-[0_0_24px_rgba(99,102,241,0.35)] scale-105'
                      : 'border-slate-200 dark:border-white/10 bg-white/90 dark:bg-[#0d1424] text-slate-400'
                  }`}
                >
                  <Sparkles className="h-4 w-4" />
                </span>
              </div>
            </div>

            {/* Lower Circular Forged Spark Hub (y = 298 / 432 = 68.98%) */}
            <div
              style={{ top: '68.98%' }}
              className="absolute left-1/2 -translate-x-1/2 -translate-y-1/2"
            >
              <div className="relative flex h-10 w-10 items-center justify-center">
                {isLowerHubActive && (
                  <span className="sf-pulse-ring absolute inset-0 rounded-full bg-brand-500/35" />
                )}
                <span
                  className={`relative inline-flex h-10 w-10 items-center justify-center rounded-full border transition-all duration-300 ${
                    isLowerHubActive
                      ? 'border-brand-400/70 bg-white dark:bg-[#131d36] text-brand-600 dark:text-brand-300 shadow-[0_0_24px_rgba(99,102,241,0.35)] scale-105'
                      : 'border-slate-200 dark:border-white/10 bg-white/90 dark:bg-[#0d1424] text-slate-400'
                  }`}
                >
                  <GitBranch className="h-4 w-4" />
                </span>
              </div>
            </div>
          </div>

          {/* Right Column: 2 Synthesized Skill Package Cards */}
          <div className="flex flex-col justify-around gap-5 lg:h-[432px] lg:py-6">
            {/* Output Card 1: SKILL.md */}
            <div
              className={`rounded-2xl border p-5 transition-all duration-300 ${
                isOutputActive(0)
                  ? 'border-brand-500/55 dark:border-brand-400/50 bg-white dark:bg-[#111a2f] shadow-[0_20px_44px_-12px_rgba(79,70,229,0.20)] -translate-y-0.5'
                  : 'border-slate-200/85 dark:border-white/10 bg-white/85 dark:bg-[#0d1424]/75 opacity-80'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3 min-w-0">
                  <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-50 dark:bg-brand-500/15 text-brand-600 dark:text-brand-300">
                    <FileCode2 className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <h4 className="truncate font-display text-sm sm:text-base font-bold text-slate-900 dark:text-white">
                      code-reviewer/SKILL.md
                    </h4>
                    <p className="mt-0.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      YAML frontmatter · 4 review stages · editable in browser
                    </p>
                  </div>
                </div>
                <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 dark:bg-white/[0.06] text-slate-500 dark:text-slate-300">
                  <ChevronRight className="h-4 w-4" />
                </span>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-white/[0.06]">
                <div className="flex items-center -space-x-1">
                  <span className="inline-flex h-6 px-2 items-center justify-center rounded-full bg-brand-100 dark:bg-brand-500/25 text-[10px] font-bold text-brand-700 dark:text-brand-200 ring-2 ring-white dark:ring-[#111a2f]">
                    MD
                  </span>
                  <span className="inline-flex h-6 px-2 items-center justify-center rounded-full bg-emerald-100 dark:bg-emerald-500/25 text-[10px] font-bold text-emerald-700 dark:text-emerald-200 ring-2 ring-white dark:ring-[#111a2f]">
                    QA
                  </span>
                  <span className="inline-flex h-6 px-2 items-center justify-center rounded-full bg-violet-100 dark:bg-violet-500/25 text-[10px] font-bold text-violet-700 dark:text-violet-200 ring-2 ring-white dark:ring-[#111a2f]">
                    AI
                  </span>
                </div>

                <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  <Sparkles className="h-3 w-3 text-brand-500" />
                  Synthesized from prompt &amp; blueprint
                </span>
              </div>
            </div>

            {/* Output Card 2: Portable ZIP Package */}
            <div
              className={`rounded-2xl border p-5 transition-all duration-300 ${
                isOutputActive(1)
                  ? 'border-brand-500/55 dark:border-brand-400/50 bg-white dark:bg-[#111a2f] shadow-[0_20px_44px_-12px_rgba(79,70,229,0.20)] -translate-y-0.5'
                  : 'border-slate-200/85 dark:border-white/10 bg-white/85 dark:bg-[#0d1424]/75 opacity-80'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-start gap-3 min-w-0">
                  <span className="mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-50 dark:bg-emerald-500/15 text-emerald-600 dark:text-emerald-300">
                    <FolderArchive className="h-4 w-4" />
                  </span>
                  <div className="min-w-0">
                    <h4 className="truncate font-display text-sm sm:text-base font-bold text-slate-900 dark:text-white">
                      code-reviewer.zip (Portable Bundle)
                    </h4>
                    <p className="mt-0.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                      5 files · SKILL.md · README.md · references/ · examples/
                    </p>
                  </div>
                </div>
                <span className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-slate-100 dark:bg-white/[0.06] text-slate-500 dark:text-slate-300">
                  <ChevronRight className="h-4 w-4" />
                </span>
              </div>

              <div className="mt-4 flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-slate-100 dark:border-white/[0.06]">
                <div className="flex items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 dark:bg-emerald-500/15 border border-emerald-200/80 dark:border-emerald-400/25 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                    <ShieldCheck className="h-3 w-3" />
                    Quality 98/100
                  </span>
                  <span className="inline-flex items-center rounded-full bg-amber-50 dark:bg-amber-500/15 border border-amber-200/80 dark:border-amber-400/25 px-2.5 py-0.5 font-mono text-[10px] font-semibold text-amber-700 dark:text-amber-300">
                    ZIP
                  </span>
                </div>

                <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-slate-500 dark:text-slate-400">
                  Ready for one-click download
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Bottom Narrative Stepper Bar */}
      <div className="relative z-10 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 border-t border-slate-200/80 dark:border-white/10 bg-slate-50/70 dark:bg-white/[0.02] px-5 py-4 sm:px-7">
        <div className="flex items-start gap-3.5 max-w-2xl">
          <span className="mt-0.5 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-brand-500/10 dark:bg-brand-400/15 font-mono text-xs font-bold text-brand-600 dark:text-brand-300">
            {current.number}
          </span>
          <div>
            <p className="font-display text-sm font-bold text-slate-900 dark:text-white">
              {current.title}
            </p>
            <p className="mt-0.5 text-xs sm:text-sm leading-relaxed text-slate-600 dark:text-slate-400">
              {current.description}
            </p>
          </div>
        </div>

        <div className="flex items-center justify-end gap-4 shrink-0">
          {/* Progress Pill Dots */}
          <div className="flex items-center gap-2" role="tablist" aria-label="Workflow steps">
            {WORKFLOW_STEPS.map((step, idx) => {
              const active = idx === stepIndex;
              return (
                <button
                  key={step.number}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  aria-label={`Step ${step.number}: ${step.title}`}
                  onClick={() => setStepIndex(idx)}
                  className={`h-2 rounded-full transition-all duration-300 ${
                    active
                      ? 'w-6 bg-brand-600 dark:bg-brand-400'
                      : 'w-2 bg-slate-300 dark:bg-slate-700 hover:bg-slate-400 dark:hover:bg-slate-500'
                  }`}
                />
              );
            })}
          </div>

          {/* Circular Next Step Button */}
          <button
            type="button"
            onClick={handleNext}
            aria-label="Next workflow step"
            title="Next step"
            className="inline-flex h-10 w-10 items-center justify-center rounded-full border border-slate-200/85 dark:border-white/10 bg-white dark:bg-[#0d1424] text-slate-700 dark:text-slate-200 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-brand-500/45 hover:text-brand-600 dark:hover:text-brand-300 hover:shadow-md"
          >
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
