import { useEffect, useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  ArrowRight,
  BookOpen,
  Code2,
  Database,
  FlaskConical,
  Rocket,
  Search,
  Shield,
  Sparkles,
} from 'lucide-react';
import { Card, CardContent } from '../../components/ui/Card';
import { Button } from '../../components/ui/Button';
import { Badge } from '../../components/ui/Badge';
import { apiService } from '../../services/api';
import type { SkillTemplate } from '../../types/api';

const iconMap: Record<string, typeof Sparkles> = {
  code: Code2,
  book: BookOpen,
  flask: FlaskConical,
  shield: Shield,
  database: Database,
  rocket: Rocket,
  sparkles: Sparkles,
};

export function TemplatesGalleryPage() {
  const navigate = useNavigate();
  const [templates, setTemplates] = useState<SkillTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');

  useEffect(() => {
    apiService
      .listTemplates()
      .then(setTemplates)
      .catch(() => setTemplates([]))
      .finally(() => setLoading(false));
  }, []);

  const categories = useMemo(() => {
    const set = new Set(templates.map((t) => t.category.toLowerCase()));
    return ['all', ...Array.from(set)];
  }, [templates]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return templates.filter((t) => {
      if (category !== 'all' && t.category.toLowerCase() !== category) return false;
      if (q) {
        const hay = `${t.title} ${t.summary} ${t.description} ${t.category}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [templates, search, category]);

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
          Starter Templates
        </h2>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Pick a battle-tested skill blueprint to pre-fill the generator, customize it for your stack, and generate in one click.
        </p>
      </div>

      <div className="flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search templates (e.g. Code Reviewer, API Doc Writer, Unit Tests)..."
            className="w-full rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          />
        </div>

        <div className="flex flex-wrap gap-1.5">
          {categories.map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`rounded-xl px-3 py-2 text-xs font-semibold capitalize transition-colors ${
                category === cat
                  ? 'bg-brand-600 text-white'
                  : 'border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-800'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">Loading templates...</div>
      ) : filtered.length === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-sm text-slate-500">
            No templates match your search.
          </CardContent>
        </Card>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {filtered.map((tpl) => {
            const Icon = iconMap[tpl.icon] || Sparkles;
            return (
              <Card key={tpl.id} className="flex flex-col justify-between p-5">
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-50 dark:bg-brand-950/60 text-brand-600 dark:text-brand-400">
                      <Icon className="h-5 w-5" />
                    </div>
                    <Badge variant="neutral">{tpl.category}</Badge>
                  </div>

                  <div>
                    <h3 className="text-base font-semibold text-slate-900 dark:text-white">
                      {tpl.title}
                    </h3>
                    <p className="mt-1 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
                      {tpl.summary}
                    </p>
                  </div>

                  {tpl.capabilities.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-1">
                      {tpl.capabilities.slice(0, 3).map((cap) => (
                        <Badge key={cap} variant="brand">
                          {cap}
                        </Badge>
                      ))}
                    </div>
                  )}
                </div>

                <div className="mt-5 pt-3 border-t border-slate-100 dark:border-slate-800/80">
                  <Button
                    variant="secondary"
                    className="w-full"
                    onClick={() => navigate(`/app?template=${encodeURIComponent(tpl.id)}`)}
                  >
                    Use This Template
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Button>
                </div>
              </Card>
            );
          })}
        </div>
      )}
    </div>
  );
}
