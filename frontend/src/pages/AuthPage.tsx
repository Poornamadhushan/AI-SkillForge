import { useEffect, useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, Info, Lock, Mail, User } from 'lucide-react';
import { Logo } from '../components/ui/Logo';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import { useAuth } from '../context/AuthContext';
import { apiService, extractApiErrorMessage } from '../services/api';

export function AuthPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const { isAuthenticated, login, register } = useAuth();

  const [signupsEnabled, setSignupsEnabled] = useState(true);
  const [firstUserSetup, setFirstUserSetup] = useState(false);
  const [mode, setMode] = useState<'signin' | 'signup'>(
    searchParams.get('mode') === 'signup' ? 'signup' : 'signin'
  );

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiService
      .getAuthConfig()
      .then((cfg) => {
        setSignupsEnabled(cfg.signups_enabled);
        setFirstUserSetup(cfg.first_user_setup);
        if (!cfg.signups_enabled) {
          setMode('signin');
        } else if (cfg.first_user_setup) {
          setMode('signup');
        }
      })
      .catch(() => {
        // default open sign-ups if offline
      });
  }, []);

  if (isAuthenticated) {
    return <Navigate to="/app" replace />;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      if (mode === 'signin') {
        await login(email.trim(), password);
      } else {
        await register(email.trim(), fullName.trim(), password);
      }
      navigate('/app');
    } catch (err) {
      setError(extractApiErrorMessage(err, 'Could not sign in. Please check your details.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#fafafa] dark:bg-[#060913] text-slate-900 dark:text-slate-100 bg-grid-pattern">
      <div className="px-4 sm:px-8 pt-4 relative z-20">
        <header className="sf-pill-nav mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6">
          <Link
            to="/"
            className="inline-flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium text-slate-600 dark:text-slate-300 hover:bg-slate-100/80 dark:hover:bg-white/[0.06] hover:text-brand-600 dark:hover:text-brand-300 transition-colors"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to Home
          </Link>
          <ThemeToggle />
        </header>
      </div>

      <main className="relative z-10 flex-1 flex items-center justify-center p-4 sm:p-6">
        <div className="w-full max-w-md space-y-6">
          <div className="flex flex-col items-center text-center space-y-2">
            <Logo />
            <h1 className="text-2xl font-bold tracking-tight pt-2">
              {mode === 'signin' ? 'Welcome back' : 'Create your account'}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400">
              {mode === 'signin'
                ? 'Sign in to create, edit, and export your AI skills'
                : 'Start building reusable AI skills in seconds'}
            </p>
          </div>

          <Card className="rounded-3xl">
            <CardContent className="p-6 sm:p-7 space-y-5">
              {signupsEnabled ? (
                <div className="grid grid-cols-2 rounded-full bg-slate-100/90 dark:bg-white/[0.05] border border-slate-200/70 dark:border-white/10 p-1">
                  <button
                    type="button"
                    onClick={() => {
                      setMode('signin');
                      setError(null);
                    }}
                    className={`rounded-full py-2 text-xs font-semibold transition-all ${
                      mode === 'signin'
                        ? 'bg-white dark:bg-[#131d36] text-slate-900 dark:text-white shadow-sm'
                        : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
                    }`}
                  >
                    Sign In
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setMode('signup');
                      setError(null);
                    }}
                    className={`rounded-full py-2 text-xs font-semibold transition-all ${
                      mode === 'signup'
                        ? 'bg-white dark:bg-[#131d36] text-slate-900 dark:text-white shadow-sm'
                        : 'text-slate-500 dark:text-slate-400 hover:text-slate-800 dark:hover:text-slate-200'
                    }`}
                  >
                    Create Account
                  </button>
                </div>
              ) : (
                <div className="flex items-start gap-2 rounded-2xl border border-amber-200 dark:border-amber-800/60 bg-amber-50 dark:bg-amber-950/30 p-3 text-xs text-amber-800 dark:text-amber-200">
                  <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-500" />
                  <span>
                    New account registration is currently closed by the administrator. Sign in with an existing account below.
                  </span>
                </div>
              )}

              {firstUserSetup && (
                <div className="flex items-start gap-2 rounded-2xl border border-brand-200/70 dark:border-brand-800/50 bg-brand-50/70 dark:bg-brand-950/30 p-3 text-xs text-brand-800 dark:text-brand-300">
                  <Info className="h-4 w-4 shrink-0 mt-0.5" />
                  <span>
                    Initial workspace setup: the first account registered becomes the platform{' '}
                    <strong>Administrator</strong>.
                  </span>
                </div>
              )}

              {error && (
                <div className="flex items-start gap-2 rounded-2xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 p-3 text-xs text-rose-800 dark:text-rose-200">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
                  <span>{error}</span>
                </div>
              )}

              <form onSubmit={handleSubmit} className="space-y-4">
                {mode === 'signup' && (
                  <div className="space-y-1.5">
                    <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                      Your Name
                    </label>
                    <div className="relative">
                      <User className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
                      <input
                        type="text"
                        required
                        minLength={2}
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Jane Doe"
                        className="w-full rounded-full border border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#090e1c] pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                      />
                    </div>
                  </div>
                )}

                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                    Email
                  </label>
                  <div className="relative">
                    <Mail className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="you@example.com"
                      className="w-full rounded-full border border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#090e1c] pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                    />
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                    Password {mode === 'signup' && <span className="text-slate-400">(at least 8 characters)</span>}
                  </label>
                  <div className="relative">
                    <Lock className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="password"
                      required
                      minLength={mode === 'signup' ? 8 : 1}
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full rounded-full border border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#090e1c] pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                    />
                  </div>
                </div>

                <Button type="submit" loading={submitting} className="w-full" size="lg">
                  {mode === 'signin' ? 'Sign In' : 'Create Account'}
                </Button>
              </form>
            </CardContent>
          </Card>
        </div>
      </main>
    </div>
  );
}
