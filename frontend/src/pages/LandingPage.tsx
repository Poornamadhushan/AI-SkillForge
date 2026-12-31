import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  CheckCircle2,
  Code2,
  Database,
  Download,
  Edit3,
  FlaskConical,
  Rocket,
  Shield,
  ShieldCheck,
  Sparkles,
  Terminal,
  Wand2,
} from 'lucide-react';
import { Logo } from '../components/ui/Logo';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Card } from '../components/ui/Card';
import { Reveal } from '../components/ui/Reveal';
import { SkillWorkflowAnimator } from '../components/home/SkillWorkflowAnimator';
import { useAuth } from '../context/AuthContext';
import { apiService } from '../services/api';
import type { SkillTemplate } from '../types/api';

const fallbackExamples = [
  {
    title: 'Code Reviewer',
    category: 'engineering',
    icon: 'code',
    summary: 'Reviews pull requests for logic bugs, edge cases, and maintainability with file and line feedback.',
  },
  {
    title: 'API Doc Writer',
    category: 'documentation',
    icon: 'book',
    summary: 'Generates copy-paste-ready API reference docs, request examples, and error tables.',
  },
  {
    title: 'Unit Test Generator',
    category: 'testing',
    icon: 'flask',
    summary: 'Designs deterministic unit and boundary tests tailored to your test runner.',
  },
  {
    title: 'Security Auditor',
    category: 'security',
    icon: 'shield',
    summary: 'Audits authentication, access control, and input handling against common vulnerabilities.',
  },
  {
    title: 'Database & SQL Designer',
    category: 'data',
    icon: 'database',
    summary: 'Creates normalized schemas, index recommendations, and reversible migrations.',
  },
  {
    title: 'Release Notes Writer',
    category: 'devops',
    icon: 'rocket',
    summary: 'Turns technical commit history into clear, customer-friendly release highlights.',
  },
];

const iconMap: Record<string, typeof Sparkles> = {
  code: Code2,
  book: BookOpen,
  flask: FlaskConical,
  shield: Shield,
  database: Database,
  rocket: Rocket,
  sparkles: Sparkles,
};

const steps = [
  {
    icon: Wand2,
    step: '01',
    title: 'Describe your workflow',
    description:
      'Write what you want your AI assistant to do in plain English, or start from a ready-made template.',
  },
  {
    icon: Edit3,
    step: '02',
    title: 'Refine and check quality',
    description:
      'Preview and edit every generated file in your browser, then run built-in structural and AI quality checks.',
  },
  {
    icon: Download,
    step: '03',
    title: 'Download and use anywhere',
    description:
      'Export a clean ZIP skill package containing SKILL.md, README, and guides ready for your AI coding agent.',
  },
];

const previewLines: Array<{
  num: string;
  content: JSX.Element;
}> = [
  { num: '01', content: <span className="text-slate-500">---</span> },
  {
    num: '02',
    content: (
      <>
        <span className="text-sky-400">name</span>
        <span className="text-slate-500">: </span>
        <span className="text-emerald-300">code-reviewer</span>
      </>
    ),
  },
  {
    num: '03',
    content: (
      <>
        <span className="text-sky-400">description</span>
        <span className="text-slate-500">: </span>
        <span className="text-emerald-300">Reviews pull requests for bugs,</span>
      </>
    ),
  },
  {
    num: '04',
    content: <span className="text-emerald-300 pl-14">security risks, and clarity.</span>,
  },
  { num: '05', content: <span className="text-slate-500">---</span> },
  { num: '06', content: <span>&nbsp;</span> },
  {
    num: '07',
    content: (
      <span className="font-semibold text-white">
        <span className="text-indigo-400"># </span>Pull Request Code Reviewer
      </span>
    ),
  },
  { num: '08', content: <span>&nbsp;</span> },
  {
    num: '09',
    content: (
      <span className="font-medium text-indigo-300">
        <span className="text-indigo-500">## </span>When to Activate
      </span>
    ),
  },
  {
    num: '10',
    content: <span className="text-slate-300">Use when reviewing a git diff or pull request</span>,
  },
  {
    num: '11',
    content: <span className="text-slate-300">before merge to catch defects early.</span>,
  },
  { num: '12', content: <span>&nbsp;</span> },
  {
    num: '13',
    content: (
      <span className="font-medium text-indigo-300">
        <span className="text-indigo-500">## </span>Workflow
      </span>
    ),
  },
  {
    num: '14',
    content: (
      <>
        <span className="text-cyan-400">1. </span>
        <span className="text-slate-300">Scan changed files for correctness and edge cases.</span>
      </>
    ),
  },
  {
    num: '15',
    content: (
      <>
        <span className="text-cyan-400">2. </span>
        <span className="text-slate-300">Flag security issues and missing validation.</span>
      </>
    ),
  },
  {
    num: '16',
    content: (
      <>
        <span className="text-cyan-400">3. </span>
        <span className="text-slate-300">Group into Critical, Warning, and Suggestion.</span>
      </>
    ),
  },
  {
    num: '17',
    content: (
      <>
        <span className="text-cyan-400">4. </span>
        <span className="text-slate-300">Include exact file/line fixes and examples.</span>
      </>
    ),
  },
];

const capabilityStrip = [
  { label: 'Format', value: 'SKILL.md Standard' },
  { label: 'Validation', value: 'Static + AI Quality Audit' },
  { label: 'Delivery', value: 'One-Click ZIP Export' },
  { label: 'Inference', value: 'Azure AI Foundry' },
];

export function LandingPage() {
  const { isAuthenticated } = useAuth();
  const [templates, setTemplates] = useState<SkillTemplate[]>([]);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    apiService
      .listTemplates()
      .then((rows) => setTemplates(rows.slice(0, 6)))
      .catch(() => setTemplates([]));
  }, []);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 14);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const showcase = templates.length > 0 ? templates : fallbackExamples;

  return (
    <div className="min-h-screen overflow-x-clip bg-[#f8fafc] dark:bg-[#070a12] text-slate-900 dark:text-slate-100">
      {/* Floating Circular Pill Navbar */}
      <div className="sticky top-3 z-40 px-3 sm:px-6 lg:px-8 pt-1">
        <header
          className={`sf-pill-nav mx-auto flex h-14 max-w-6xl items-center justify-between gap-2 px-3 sm:px-5 ${
            scrolled ? 'is-scrolled' : ''
          }`}
        >
          <div className="shrink-0">
            <Logo />
          </div>
          <nav className="hidden md:flex items-center gap-1 text-[13px] font-medium text-slate-600 dark:text-slate-300">
            <a
              href="#workflow-demo"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100 dark:hover:bg-white/[0.06] hover:text-slate-900 dark:hover:text-white transition-colors"
            >
              Workflow
            </a>
            <a
              href="#how-it-works"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100 dark:hover:bg-white/[0.06] hover:text-slate-900 dark:hover:text-white transition-colors"
            >
              How It Works
            </a>
            <a
              href="#examples"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100 dark:hover:bg-white/[0.06] hover:text-slate-900 dark:hover:text-white transition-colors"
            >
              Templates
            </a>
          </nav>
          <div className="flex items-center gap-1.5 sm:gap-2 shrink-0">
            <ThemeToggle />
            {isAuthenticated ? (
              <Link to="/app">
                <Button size="sm" className="whitespace-nowrap px-3 sm:px-3.5">
                  <span className="hidden sm:inline">Open Studio</span>
                  <span className="sm:hidden">Studio</span>
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/auth">
                  <Button variant="ghost" size="sm" className="hidden sm:inline-flex whitespace-nowrap">
                    Sign In
                  </Button>
                </Link>
                <Link to="/auth?mode=signup">
                  <Button size="sm" className="whitespace-nowrap px-3 sm:px-3.5">
                    Get Started
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </Link>
              </>
            )}
          </div>
        </header>
      </div>

      {/* Hero Section */}
      <section className="relative overflow-hidden bg-grid-pattern">
        <div className="relative z-10 mx-auto max-w-6xl px-4 pt-12 pb-14 sm:px-6 sm:pt-24 sm:pb-20 lg:px-8">
          <div className="grid gap-10 lg:grid-cols-12 lg:items-center lg:gap-10">
            {/* Left Copy Column */}
            <div className="min-w-0 lg:col-span-6 space-y-5 sm:space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-slate-200/90 dark:border-white/12 bg-white/90 dark:bg-white/[0.04] px-3 py-1 text-xs font-medium text-slate-700 dark:text-slate-300 shadow-sm backdrop-blur-md">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
                <span className="font-mono text-[11px] tracking-wide">AI Skill Engineering Studio</span>
              </div>

              <h1 className="text-[32px] leading-[1.12] font-bold tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-[54px] sm:leading-[1.08]">
                Turn repeatable workflows into{' '}
                <span className="text-brand-600 dark:text-indigo-400">
                  structured AI skills.
                </span>
              </h1>

              <p className="max-w-xl text-[15px] sm:text-base font-normal leading-relaxed text-slate-600 dark:text-slate-400">
                Stop rewriting the same instructions in every chat. Describe a task once and
                SkillForge produces a clean, validated skill package ready to edit, audit, and
                export across your favorite AI coding agents.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                <Link to={isAuthenticated ? '/app' : '/auth?mode=signup'}>
                  <Button size="lg">
                    {isAuthenticated ? 'Open Skill Studio' : 'Create Your First Skill'}
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <a href="#examples">
                  <Button variant="secondary" size="lg">
                    Browse Templates
                  </Button>
                </a>
              </div>

              <div className="flex flex-wrap items-center gap-x-5 gap-y-2 pt-2 text-xs font-medium text-slate-500 dark:text-slate-400">
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Editable in browser
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Built-in quality check
                </span>
                <span className="inline-flex items-center gap-1.5">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Instant ZIP export
                </span>
              </div>
            </div>

            {/* Right Syntax-Highlighted Code Window */}
            <div className="min-w-0 lg:col-span-6">
              <div className="sf-code-window overflow-hidden rounded-2xl">
                {/* Editor Title Bar */}
                <div className="flex items-center justify-between gap-2 border-b border-white/[0.08] bg-white/[0.025] px-3 sm:px-4 py-3">
                  <div className="flex items-center gap-2 sm:gap-3 min-w-0">
                    <div className="hidden sm:flex items-center gap-1.5 shrink-0" aria-hidden="true">
                      <span className="h-2.5 w-2.5 rounded-full bg-slate-600/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-slate-600/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-slate-600/80" />
                    </div>
                    <div className="flex items-center gap-1.5 rounded-md border border-white/[0.08] bg-white/[0.04] px-2.5 py-0.5 font-mono text-[11px] text-slate-200 min-w-0">
                      <Terminal className="h-3 w-3 text-cyan-400 shrink-0" />
                      <span className="truncate">code-reviewer/SKILL.md</span>
                    </div>
                  </div>
                  <span className="inline-flex items-center gap-1 rounded-full border border-emerald-400/25 bg-emerald-500/10 px-2 sm:px-2.5 py-0.5 font-mono text-[10px] font-medium text-emerald-300 shrink-0">
                    <ShieldCheck className="h-3 w-3" />
                    98/100
                  </span>
                </div>

                {/* Syntax Highlighted Lines */}
                <div className="overflow-x-auto px-3 sm:px-4 py-4 sm:py-5 font-mono text-[11px] sm:text-[12px] leading-[1.7] tabular-nums">
                  {previewLines.map((line) => (
                    <div key={line.num} className="flex gap-4">
                      <span className="select-none text-slate-600 text-right w-5 shrink-0">
                        {line.num}
                      </span>
                      <div className="whitespace-pre">{line.content}</div>
                    </div>
                  ))}
                </div>

                {/* Subtle Status Footer */}
                <div className="flex items-center justify-between border-t border-white/[0.06] bg-white/[0.015] px-4 py-2 font-mono text-[10px] text-slate-400">
                  <span>UTF-8 | Markdown + YAML</span>
                  <span className="text-emerald-400/90">Ready to export</span>
                </div>
              </div>
            </div>
          </div>

          {/* Clean Architectural Spec Strip */}
          <div className="mt-16 grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-slate-200/80 dark:border-white/[0.08] bg-slate-200/70 dark:bg-white/[0.08] lg:grid-cols-4">
            {capabilityStrip.map((item) => (
              <div
                key={item.label}
                className="bg-white/95 dark:bg-[#0b101b] px-5 py-4 transition-colors"
              >
                <p className="font-mono text-[10px] font-medium uppercase tracking-[0.16em] text-slate-400 dark:text-slate-500">
                  {item.label}
                </p>
                <p className="mt-1 text-sm font-semibold text-slate-900 dark:text-white">
                  {item.value}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Interactive Workflow Synthesis */}
      <section
        id="workflow-demo"
        className="relative border-t border-slate-200/75 dark:border-white/[0.08] bg-grid-pattern py-16 sm:py-22"
      >
        <div className="relative z-10 mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <Reveal>
            <div className="mb-10 max-w-2xl">
              <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-600 dark:text-indigo-400">
                Live Synthesis
              </p>
              <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                Watch your idea compile into a skill package
              </h2>
              <p className="mt-2.5 text-[15px] leading-relaxed text-slate-600 dark:text-slate-400">
                Scroll to observe each stage synthesize automatically, or click any signal, step indicator, Pause, or Replay to inspect the flow.
              </p>
            </div>
          </Reveal>

          <Reveal delayMs={80}>
            <SkillWorkflowAnimator />
          </Reveal>
        </div>
      </section>

      {/* How It Works */}
      <section
        id="how-it-works"
        className="border-t border-slate-200/75 dark:border-white/[0.08] py-16 sm:py-20"
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <Reveal>
            <div className="max-w-xl">
              <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-600 dark:text-indigo-400">
                How It Works
              </p>
              <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                Three steps from prompt to portable bundle
              </h2>
            </div>
          </Reveal>

          <div className="mt-10 grid gap-5 md:grid-cols-3">
            {steps.map((item, idx) => {
              const Icon = item.icon;
              return (
                <Reveal key={item.title} delayMs={idx * 70}>
                  <Card interactive className="h-full p-6 rounded-2xl">
                    <div className="flex items-center justify-between">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/[0.06] border border-slate-200/80 dark:border-white/10 text-brand-600 dark:text-indigo-400">
                        <Icon className="h-[18px] w-[18px]" />
                      </div>
                      <span className="font-mono text-xs font-medium tabular-nums text-slate-400 dark:text-slate-500">
                        {item.step}
                      </span>
                    </div>
                    <h3 className="mt-5 text-base font-semibold text-slate-900 dark:text-white">
                      {item.title}
                    </h3>
                    <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-400">
                      {item.description}
                    </p>
                  </Card>
                </Reveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* Starter Templates Showcase */}
      <section
        id="examples"
        className="border-t border-slate-200/75 dark:border-white/[0.08] bg-slate-100/45 dark:bg-[#090d17]/70 py-16 sm:py-20"
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8">
          <Reveal>
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
              <div className="max-w-xl">
                <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.18em] text-brand-600 dark:text-indigo-400">
                  Starter Templates
                </p>
                <h2 className="mt-2.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                  Start from proven blueprints
                </h2>
                <p className="mt-2 text-[15px] leading-relaxed text-slate-600 dark:text-slate-400">
                  Select a template, adapt it to your team conventions, and generate a complete package in seconds.
                </p>
              </div>
              <Link to={isAuthenticated ? '/app/templates' : '/auth?mode=signup'}>
                <Button variant="secondary">
                  View All Templates
                  <ArrowUpRight className="h-4 w-4" />
                </Button>
              </Link>
            </div>
          </Reveal>

          <div className="mt-10 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {showcase.map((tpl, idx) => {
              const Icon = iconMap[tpl.icon] || Sparkles;
              return (
                <Reveal key={tpl.title} delayMs={idx * 50}>
                  <Link
                    to={isAuthenticated ? '/app/templates' : '/auth?mode=signup'}
                    className="block h-full group"
                  >
                    <Card interactive className="h-full p-5 sm:p-6 flex flex-col justify-between rounded-2xl">
                      <div>
                        <div className="flex items-center justify-between">
                          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-100 dark:bg-white/[0.05] border border-slate-200/80 dark:border-white/10 text-slate-700 dark:text-slate-300 group-hover:text-brand-600 dark:group-hover:text-indigo-400 transition-colors">
                            <Icon className="h-4 w-4" />
                          </div>
                          <Badge variant="neutral" className="font-mono text-[10px] uppercase tracking-wider">
                            {tpl.category}
                          </Badge>
                        </div>
                        <h3 className="mt-4 text-[15px] font-semibold text-slate-900 dark:text-white group-hover:text-brand-600 dark:group-hover:text-indigo-300 transition-colors">
                          {tpl.title}
                        </h3>
                        <p className="mt-1.5 text-[13px] leading-relaxed text-slate-600 dark:text-slate-400">
                          {tpl.summary}
                        </p>
                      </div>
                    </Card>
                  </Link>
                </Reveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* Clean Minimal Footer */}
      <footer className="border-t border-slate-200/75 dark:border-white/[0.08] py-10">
        <div className="mx-auto max-w-6xl px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-5">
          <div className="flex items-center gap-4">
            <Logo />
            <span className="hidden sm:inline-block h-4 w-px bg-slate-200 dark:bg-white/10" />
            <span className="text-xs text-slate-500 dark:text-slate-400">
              AI Skill Engineering Platform
            </span>
          </div>
          <Link to={isAuthenticated ? '/app' : '/auth?mode=signup'}>
            <Button size="sm">
              {isAuthenticated ? 'Go to Skill Studio' : 'Create Free Account'}
              <ArrowRight className="h-3.5 w-3.5" />
            </Button>
          </Link>
        </div>
      </footer>
    </div>
  );
}
