import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Code2,
  Database,
  Download,
  Edit3,
  FlaskConical,
  FolderArchive,
  Rocket,
  Shield,
  ShieldCheck,
  Sparkles,
  Wand2,
} from 'lucide-react';
import { Logo } from '../components/ui/Logo';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Card, CardContent } from '../components/ui/Card';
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
    summary: 'Reviews pull requests for logic bugs, edge cases, and maintainability with file/line feedback.',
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
    step: '1',
    title: 'Describe Your Workflow',
    description:
      'Write what you want your AI assistant to do in plain English — or start from a ready-made template.',
  },
  {
    icon: Edit3,
    step: '2',
    title: 'Refine & Check Quality',
    description:
      'Preview and edit every generated file right in your browser, and run built-in quality checks and suggestions.',
  },
  {
    icon: Download,
    step: '3',
    title: 'Download & Use Anywhere',
    description:
      'Export a clean ZIP skill package (SKILL.md, README, and guides) ready to drop into your favorite AI coding agent.',
  },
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
    <div className="min-h-screen bg-[#fafafa] dark:bg-[#060913] text-slate-900 dark:text-slate-100">
      {/* Floating Circular Pill Navbar (Portfolio_V3 style) */}
      <div className="sticky top-3 z-40 px-4 sm:px-6 lg:px-8 pt-1">
        <header
          className={`sf-pill-nav mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 ${
            scrolled ? 'is-scrolled' : ''
          }`}
        >
          <Logo />
          <nav className="hidden md:flex items-center gap-2 text-sm font-medium text-slate-600 dark:text-slate-300">
            <a
              href="#workflow-demo"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100/90 dark:hover:bg-white/[0.06] hover:text-brand-600 dark:hover:text-brand-300 transition-colors"
            >
              Live Workflow
            </a>
            <a
              href="#how-it-works"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100/90 dark:hover:bg-white/[0.06] hover:text-brand-600 dark:hover:text-brand-300 transition-colors"
            >
              How It Works
            </a>
            <a
              href="#examples"
              className="rounded-full px-3.5 py-1.5 hover:bg-slate-100/90 dark:hover:bg-white/[0.06] hover:text-brand-600 dark:hover:text-brand-300 transition-colors"
            >
              Starter Templates
            </a>
          </nav>
          <div className="flex items-center gap-2.5">
            <ThemeToggle />
            {isAuthenticated ? (
              <Link to="/app">
                <Button size="sm">
                  Open Skill Studio
                  <ArrowRight className="h-3.5 w-3.5" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/auth">
                  <Button variant="secondary" size="sm">
                    Sign In
                  </Button>
                </Link>
                <Link to="/auth?mode=signup">
                  <Button size="sm">
                    Get Started Free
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
        <div className="pointer-events-none absolute inset-x-0 -top-36 -z-10 flex justify-center blur-3xl">
          <div className="h-72 w-[44rem] rounded-full bg-gradient-to-tr from-brand-500/20 via-violet-500/15 to-sky-400/15" />
        </div>

        <div className="relative z-10 mx-auto max-w-7xl px-4 pt-12 pb-16 sm:px-6 sm:pt-20 sm:pb-24 lg:px-8">
          <div className="grid gap-12 lg:grid-cols-12 lg:items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full border border-brand-200/80 dark:border-brand-400/25 bg-white/90 dark:bg-brand-500/10 px-3.5 py-1.5 text-xs font-semibold text-brand-700 dark:text-brand-300 shadow-sm backdrop-blur-md">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-emerald-500" />
                </span>
                <Sparkles className="h-3.5 w-3.5" />
                <span>AI Skill Generator for Modern Teams</span>
              </div>

              <h1 className="text-4xl font-extrabold tracking-tight text-slate-900 dark:text-white sm:text-5xl lg:text-6xl">
                Turn Your Best Workflows into{' '}
                <span className="bg-gradient-to-r from-brand-500 via-violet-500 to-sky-500 bg-clip-text text-transparent">
                  Reusable AI Skills
                </span>
              </h1>

              <p className="max-w-2xl text-base sm:text-lg leading-relaxed text-slate-600 dark:text-slate-300">
                Stop rewriting the same instructions in every chat. Describe a task once and
                AI SkillForge creates a structured, editable skill package you can download and
                share across your favorite AI coding assistants.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link to={isAuthenticated ? '/app' : '/auth?mode=signup'}>
                  <Button size="lg">
                    {isAuthenticated ? 'Create a Skill' : 'Create Your First Skill'}
                    <ArrowRight className="h-4 w-4" />
                  </Button>
                </Link>
                <a href="#examples">
                  <Button variant="secondary" size="lg">
                    Explore Examples
                  </Button>
                </a>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-3 text-xs font-medium text-slate-600 dark:text-slate-300">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-white/[0.04] px-3 py-1 backdrop-blur-sm">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Ready-to-use SKILL.md packages
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-white/[0.04] px-3 py-1 backdrop-blur-sm">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  Built-in editor &amp; quality check
                </span>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-200/80 dark:border-white/10 bg-white/80 dark:bg-white/[0.04] px-3 py-1 backdrop-blur-sm">
                  <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500" />
                  One-click ZIP export
                </span>
              </div>
            </div>

            {/* Product Output Preview Card */}
            <div className="lg:col-span-5">
              <Card className="overflow-hidden rounded-3xl">
                <div className="flex items-center justify-between border-b border-slate-200/80 dark:border-white/10 bg-slate-100/70 dark:bg-white/[0.03] px-4 py-3.5">
                  <div className="flex items-center gap-2.5">
                    <div className="flex items-center gap-1.5" aria-hidden="true">
                      <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                      <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                    </div>
                    <FolderArchive className="h-4 w-4 text-brand-500 ml-1" />
                    <span className="font-mono text-xs font-semibold text-slate-700 dark:text-slate-200">
                      code-reviewer/SKILL.md
                    </span>
                  </div>
                  <Badge variant="success">
                    <ShieldCheck className="h-3 w-3" />
                    Quality 98/100
                  </Badge>
                </div>
                <CardContent className="p-5 font-mono text-xs leading-relaxed text-slate-700 dark:text-slate-300 bg-white/95 dark:bg-[#090e1c]/95">
                  <pre className="overflow-x-auto whitespace-pre-wrap">
{`---
name: code-reviewer
description: Reviews pull requests for bugs, security risks, and clarity.
---
# Pull Request Code Reviewer

## When to Activate
Use whenever reviewing a git diff or pull request before merge.

## Workflow
1. Scan changed files for correctness and edge cases.
2. Flag security issues and missing input validation.
3. Group feedback into Critical, Warning, and Suggestion.
4. Provide exact file/line references and concrete fixes.`}
                  </pre>
                </CardContent>
              </Card>
            </div>
          </div>
        </div>
      </section>

      {/* Scroll-Triggered Interactive AI Workflow Synthesis Animator */}
      <section
        id="workflow-demo"
        className="relative border-t border-slate-200/70 dark:border-white/10 bg-grid-pattern py-16 sm:py-20"
      >
        <div className="relative z-10 mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <Reveal>
            <div className="mb-8 flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
              <div className="max-w-2xl">
                <Badge variant="brand">
                  <Sparkles className="h-3 w-3" />
                  Interactive Workflow Simulation
                </Badge>
                <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                  Watch How Your Idea Becomes a Complete AI Skill Package
                </h2>
                <p className="mt-2 text-sm sm:text-base text-slate-600 dark:text-slate-400">
                  Scroll to watch each stage synthesize automatically — or click any input signal, step dot, Pause, or Replay to inspect the flow.
                </p>
              </div>
            </div>
          </Reveal>

          <Reveal delayMs={100}>
            <SkillWorkflowAnimator />
          </Reveal>
        </div>
      </section>

      {/* How It Works */}
      <section
        id="how-it-works"
        className="border-t border-slate-200/70 dark:border-white/10 mx-auto max-w-7xl px-4 py-16 sm:px-6 sm:py-20 lg:px-8"
      >
        <Reveal>
          <div className="max-w-2xl">
            <Badge variant="brand">Simple 3-Step Workflow</Badge>
            <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
              From Idea to Downloadable Skill Package in Minutes
            </h2>
          </div>
        </Reveal>

        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {steps.map((item, idx) => {
            const Icon = item.icon;
            return (
              <Reveal key={item.title} delayMs={idx * 90}>
                <Card interactive className="h-full p-6 rounded-3xl">
                  <div className="flex items-center justify-between">
                    <div className="flex h-11 w-11 items-center justify-center rounded-full bg-brand-50 dark:bg-brand-500/15 border border-brand-200/70 dark:border-brand-400/20 text-brand-600 dark:text-brand-300">
                      <Icon className="h-5 w-5" />
                    </div>
                    <span className="rounded-full border border-slate-200/80 dark:border-white/10 bg-slate-50 dark:bg-white/[0.04] px-3 py-0.5 font-mono text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
                      Step {item.step}
                    </span>
                  </div>
                  <h3 className="mt-5 text-base font-bold text-slate-900 dark:text-white">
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
      </section>

      {/* Starter Templates Showcase */}
      <section
        id="examples"
        className="border-t border-slate-200/70 dark:border-white/10 bg-slate-100/50 dark:bg-[#080d1a]/60 py-16 sm:py-20"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <Reveal>
            <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-4">
              <div className="max-w-2xl">
                <Badge variant="brand">Starter Templates</Badge>
                <h2 className="mt-3 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                  Start from Proven Skill Blueprints
                </h2>
                <p className="mt-2 text-sm sm:text-base text-slate-600 dark:text-slate-400">
                  Pick any template after signing in, customize it for your team&apos;s conventions, and generate a complete package.
                </p>
              </div>
              <Link to={isAuthenticated ? '/app/templates' : '/auth?mode=signup'}>
                <Button variant="secondary">
                  Try a Template
                  <ArrowRight className="h-4 w-4" />
                </Button>
              </Link>
            </div>
          </Reveal>

          <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {showcase.map((tpl, idx) => {
              const Icon = iconMap[tpl.icon] || Sparkles;
              return (
                <Reveal key={tpl.title} delayMs={idx * 65}>
                  <Card interactive className="h-full p-5 sm:p-6 flex flex-col justify-between rounded-3xl">
                    <div>
                      <div className="flex items-center justify-between">
                        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-brand-50 dark:bg-brand-500/15 border border-brand-200/70 dark:border-brand-400/20 text-brand-600 dark:text-brand-300">
                          <Icon className="h-4 w-4" />
                        </div>
                        <Badge variant="neutral" className="font-mono text-[11px]">
                          {tpl.category}
                        </Badge>
                      </div>
                      <h3 className="mt-4 text-base font-bold text-slate-900 dark:text-white">
                        {tpl.title}
                      </h3>
                      <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                        {tpl.summary}
                      </p>
                    </div>
                  </Card>
                </Reveal>
              );
            })}
          </div>
        </div>
      </section>

      {/* Bottom CTA */}
      <footer className="border-t border-slate-200/70 dark:border-white/10 py-12">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-6">
          <Logo />
          <div className="flex items-center gap-3">
            <Link to={isAuthenticated ? '/app' : '/auth?mode=signup'}>
              <Button>
                {isAuthenticated ? 'Go to Skill Studio' : 'Create Free Account'}
                <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
