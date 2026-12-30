import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, Navigate, useNavigate, useSearchParams } from 'react-router-dom';
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Eye,
  EyeOff,
  Info,
  Loader2,
  Lock,
  Mail,
  ShieldCheck,
  User,
} from 'lucide-react';
import { Logo } from '../components/ui/Logo';
import { ThemeToggle } from '../components/ui/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import { getLastAuthMethod, useAuth, type LastAuthMethod } from '../context/AuthContext';
import { apiService, extractApiErrorMessage } from '../services/api';
import type { OAuthProvider, OAuthProviderStatus } from '../types/api';

function GoogleIcon() {
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#EA4335"
        d="M12 10.2v3.9h5.4c-.24 1.26-.97 2.33-2.06 3.05l3.33 2.58c1.94-1.79 3.06-4.43 3.06-7.55 0-.73-.07-1.43-.19-2.1H12z"
      />
      <path
        fill="#34A853"
        d="M12 22c2.76 0 5.08-.91 6.77-2.47l-3.33-2.58c-.92.62-2.1.99-3.44.99-2.64 0-4.88-1.78-5.68-4.18H2.89v2.66A10.22 10.22 0 0 0 12 22z"
      />
      <path
        fill="#FBBC05"
        d="M6.32 13.76A6.14 6.14 0 0 1 6 11.8c0-.68.12-1.34.32-1.96V7.18H2.89A10.2 10.2 0 0 0 1.8 11.8c0 1.64.39 3.2 1.09 4.62l3.43-2.66z"
      />
      <path
        fill="#4285F4"
        d="M12 5.66c1.5 0 2.85.52 3.91 1.53l2.93-2.93C17.07 2.61 14.76 1.6 12 1.6A10.22 10.22 0 0 0 2.89 7.18l3.43 2.66c.8-2.4 3.04-4.18 5.68-4.18z"
      />
    </svg>
  );
}

function GitHubIcon() {
  return (
    <svg
      className="h-4 w-4 shrink-0 text-slate-900 dark:text-white"
      viewBox="0 0 24 24"
      fill="currentColor"
      aria-hidden="true"
    >
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M12 2C6.477 2 2 6.484 2 12.017c0 4.425 2.865 8.18 6.839 9.504.5.092.682-.217.682-.483 0-.237-.008-.868-.013-1.703-2.782.605-3.369-1.343-3.369-1.343-.454-1.158-1.11-1.466-1.11-1.466-.908-.62.069-.608.069-.608 1.003.07 1.53 1.032 1.53 1.032.892 1.53 2.341 1.088 2.91.832.092-.647.35-1.088.636-1.338-2.22-.253-4.555-1.113-4.555-4.951 0-1.093.39-1.988 1.029-2.688-.103-.253-.446-1.272.098-2.65 0 0 .84-.27 2.75 1.026A9.564 9.564 0 0 1 12 6.844a9.59 9.59 0 0 1 2.504.337c1.909-1.296 2.747-1.027 2.747-1.027.546 1.379.202 2.398.1 2.651.64.7 1.028 1.595 1.028 2.688 0 3.848-2.339 4.695-4.566 4.943.359.309.678.92.678 1.855 0 1.338-.012 2.419-.012 2.747 0 .268.18.58.688.482A10.02 10.02 0 0 0 22 12.017C22 6.484 17.522 2 12 2z"
      />
    </svg>
  );
}

function LinkedInIcon() {
  return (
    <svg className="h-4 w-4 shrink-0" viewBox="0 0 24 24" aria-hidden="true">
      <rect width="20" height="20" x="2" y="2" rx="4.5" fill="#0A66C2" />
      <path
        fill="#FFFFFF"
        d="M8.34 17.5H5.88V9.62h2.46V17.5zM7.11 8.55a1.43 1.43 0 1 1 0-2.86 1.43 1.43 0 0 1 0 2.86zM18.12 17.5h-2.45v-3.83c0-.91-.02-2.09-1.27-2.09-1.28 0-1.47 1-1.47 2.02V17.5H10.5V9.62h2.35v1.08h.03c.33-.62 1.13-1.27 2.33-1.27 2.49 0 2.91 1.64 2.91 3.77V17.5z"
      />
    </svg>
  );
}

const SOCIAL_PROVIDERS: Array<{
  id: OAuthProvider;
  label: string;
  hoverRing: string;
  Icon: () => JSX.Element;
}> = [
  {
    id: 'google',
    label: 'Google',
    hoverRing: 'hover:border-sky-400/55 dark:hover:border-sky-400/45',
    Icon: GoogleIcon,
  },
  {
    id: 'github',
    label: 'GitHub',
    hoverRing: 'hover:border-slate-400/70 dark:hover:border-slate-400/45',
    Icon: GitHubIcon,
  },
  {
    id: 'linkedin',
    label: 'LinkedIn',
    hoverRing: 'hover:border-[#0A66C2]/55 dark:hover:border-[#3897f0]/50',
    Icon: LinkedInIcon,
  },
];

export function AuthPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const { isAuthenticated, login, register, startOAuth, completeOAuthTicket } = useAuth();

  const [signupsEnabled, setSignupsEnabled] = useState(true);
  const [firstUserSetup, setFirstUserSetup] = useState(false);
  const [oauthProviders, setOauthProviders] = useState<
     Partial<Record<OAuthProvider, OAuthProviderStatus>>
  >({
    google: {
      provider: 'google',
      label: 'Google',
      enabled: false,
      callback_url: '',
    },
  });
  const [mode, setMode] = useState<'signin' | 'signup'>(
    searchParams.get('mode') === 'signup' ? 'signup' : 'signin'
  );

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [fullName, setFullName] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [oauthLoading, setOauthLoading] = useState<OAuthProvider | null>(null);
  const [exchangingTicket, setExchangingTicket] = useState<boolean>(
    Boolean(searchParams.get('oauth_ticket'))
  );
  const [error, setError] = useState<string | null>(null);
  const [unconfiguredHint, setUnconfiguredHint] = useState<{
    provider: OAuthProvider;
    label: string;
    callbackUrl: string;
  } | null>(null);
  const [showDevSetup, setShowDevSetup] = useState(false);
  const [lastMethod] = useState<LastAuthMethod | null>(() => getLastAuthMethod());

  const ticketHandledRef = useRef(false);

  // Fetch public auth & OAuth provider availability
  useEffect(() => {
    apiService
      .getAuthConfig()
      .then((cfg) => {
        setSignupsEnabled(cfg.signups_enabled);
        setFirstUserSetup(cfg.first_user_setup);
        if (cfg.oauth_providers) {
          setOauthProviders(cfg.oauth_providers);
        }
        if (!cfg.signups_enabled) {
          setMode('signin');
        } else if (cfg.first_user_setup) {
          setMode('signup');
        }
      })
      .catch(() => {
        // fallback open signups when offline
      });
  }, []);

  // Handle OAuth 2.0 callback ticket or error redirect
  useEffect(() => {
    const ticket = searchParams.get('oauth_ticket');
    const oauthError = searchParams.get('oauth_error');
    const providerParam = searchParams.get('provider');

    if (oauthError) {
      setError(oauthError);
      setExchangingTicket(false);
      setSearchParams({}, { replace: true });
      return;
    }

    if (ticket && !ticketHandledRef.current) {
      ticketHandledRef.current = true;
      setExchangingTicket(true);
      setError(null);

      completeOAuthTicket(ticket, providerParam)
        .then(() => {
          navigate('/app', { replace: true });
        })
        .catch((err) => {
          setError(
            extractApiErrorMessage(
              err,
              'Could not complete social sign-in. Please try again.'
            )
          );
          setExchangingTicket(false);
          setSearchParams({}, { replace: true });
        });
    }
  }, [searchParams, setSearchParams, completeOAuthTicket, navigate]);

  if (isAuthenticated) {
    return <Navigate to="/app" replace />;
  }

  const handleSocialLogin = async (provider: OAuthProvider, label: string) => {
    setError(null);
    setUnconfiguredHint(null);
    setShowDevSetup(false);

    const status = oauthProviders[provider];
    if (status && !status.enabled) {
      setUnconfiguredHint({
        provider,
        label,
        callbackUrl: status.callback_url,
      });
      return;
    }

    setOauthLoading(provider);
    try {
      await startOAuth(provider);
    } catch (err) {
      const msg = extractApiErrorMessage(
        err,
        `Could not start ${label} sign-in. Please try again.`
      );
      if (msg.toLowerCase().includes('not configured')) {
        setUnconfiguredHint({
          provider,
          label,
          callbackUrl:
            status?.callback_url ||
            `http://127.0.0.1:8000/api/v1/auth/oauth/${provider}/callback`,
        });
      } else {
        setError(msg);
      }
      setOauthLoading(null);
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setUnconfiguredHint(null);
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

  const anyBusy = submitting || Boolean(oauthLoading) || exchangingTicket;
  const activeSocialProviders = SOCIAL_PROVIDERS.filter(
    (p) => oauthProviders[p.id] !== undefined
  );
  const activeSocialNames = activeSocialProviders.map((p) => p.label).join(', ');

  return (
    <div className="min-h-screen flex flex-col bg-[#fafafa] dark:bg-[#060913] text-slate-900 dark:text-slate-100 bg-grid-pattern">
      {/* Floating Circular Pill Header */}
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

      <main className="relative z-10 flex-1 flex items-center justify-center px-4 py-8 sm:p-6">
        <div className="w-full max-w-[440px] space-y-5">
          {/* Brand & Headline */}
          <div className="flex flex-col items-center text-center space-y-2">
            <Logo />
            <h1 className="text-2xl sm:text-[26px] font-extrabold tracking-tight pt-1.5">
              {mode === 'signin' ? 'Welcome back' : 'Create your account'}
            </h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 max-w-sm">
              {mode === 'signin'
                ? 'Continue with one click or sign in with your email to open Skill Studio'
                : activeSocialNames
                  ? `Use ${activeSocialNames} or email to start building AI skills`
                  : 'Sign up with your email to start building AI skills'}
            </p>
          </div>

          {exchangingTicket ? (
            <Card className="rounded-3xl">
              <CardContent className="p-8 flex flex-col items-center text-center space-y-3">
                <span className="inline-flex h-12 w-12 items-center justify-center rounded-full bg-brand-500/10 text-brand-600 dark:text-brand-400">
                  <Loader2 className="h-6 w-6 animate-spin" />
                </span>
                <p className="font-display text-base font-bold text-slate-900 dark:text-white">
                  Completing secure sign-in...
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Verifying your social account and preparing your Skill Studio workspace.
                </p>
              </CardContent>
            </Card>
          ) : (
            <Card className="rounded-3xl">
              <CardContent className="p-6 sm:p-7 space-y-5">
                {/* Sign In / Create Account Mode Switcher */}
                {signupsEnabled ? (
                  <div className="grid grid-cols-2 rounded-full bg-slate-100/90 dark:bg-white/[0.05] border border-slate-200/70 dark:border-white/10 p-1">
                    <button
                      type="button"
                      disabled={anyBusy}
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
                      disabled={anyBusy}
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
                      New account registration is currently closed by the administrator. Existing accounts can still sign in below.
                    </span>
                  </div>
                )}

                {firstUserSetup && (
                  <div className="flex items-start gap-2 rounded-2xl border border-brand-200/70 dark:border-brand-800/50 bg-brand-50/70 dark:bg-brand-950/30 p-3 text-xs text-brand-800 dark:text-brand-300">
                    <Info className="h-4 w-4 shrink-0 mt-0.5" />
                    <span>
                      Initial workspace setup: the first account registered (via social login or email) becomes the platform{' '}
                      <strong>Administrator</strong>.
                    </span>
                  </div>
                )}

                {/* One-Click Social Sign-In Buttons (Active Providers Only) */}
                {activeSocialProviders.length > 0 && (
                <div className="space-y-2.5" role="group" aria-label="Social account sign in">
                  {activeSocialProviders.map(({ id, label, hoverRing, Icon }) => {
                    const isLoading = oauthLoading === id;
                    const isLastUsed = lastMethod === id;
                    return (
                      <button
                        key={id}
                        type="button"
                        disabled={anyBusy}
                        onClick={() => void handleSocialLogin(id, label)}
                        className={`group relative flex h-11 w-full items-center justify-between rounded-full border border-slate-200/90 dark:border-white/10 bg-white/95 dark:bg-[#0b1120]/95 px-4 text-sm font-medium text-slate-800 dark:text-slate-100 shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:bg-white dark:hover:bg-[#111a2f] hover:shadow-md active:translate-y-0 disabled:opacity-60 disabled:pointer-events-none ${hoverRing}`}
                      >
                        <span className="flex items-center gap-3">
                          <span className="inline-flex h-7 w-7 items-center justify-center rounded-full bg-slate-50 dark:bg-white/[0.05] border border-slate-200/70 dark:border-white/10">
                            {isLoading ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin text-brand-500" />
                            ) : (
                              <Icon />
                            )}
                          </span>
                          <span>Continue with {label}</span>
                        </span>

                        <span className="flex items-center gap-2">
                          {isLastUsed && (
                            <span className="rounded-full bg-brand-50 dark:bg-brand-500/15 border border-brand-200/80 dark:border-brand-400/25 px-2 py-0.5 font-mono text-[10px] font-semibold text-brand-700 dark:text-brand-300">
                              Last used
                            </span>
                          )}
                          <ArrowRight className="h-3.5 w-3.5 text-slate-400 transition-transform duration-200 group-hover:translate-x-0.5 group-hover:text-slate-700 dark:group-hover:text-slate-200" />
                        </span>
                      </button>
                    );
                  })}
                </div>
                )}

                {/* Friendly inline guidance when an OAuth provider isn't configured in .env yet */}
                {unconfiguredHint && (
                  <div className="rounded-2xl border border-amber-200/90 dark:border-amber-500/30 bg-amber-50/90 dark:bg-amber-950/30 p-3.5 text-xs text-amber-900 dark:text-amber-200 space-y-2">
                    <div className="flex items-start gap-2">
                      <Info className="h-4 w-4 shrink-0 mt-0.5 text-amber-600 dark:text-amber-400" />
                      <div className="space-y-1">
                        <p className="font-semibold">
                          {unconfiguredHint.label} OAuth credentials are not configured on this server yet.
                        </p>
                        <p className="text-amber-800/90 dark:text-amber-200/80">
                          Sign in with email below, or configure {unconfiguredHint.label} OAuth in{' '}
                          <code className="font-mono">backend/.env</code> to enable one-click {unconfiguredHint.label} login.
                        </p>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => setShowDevSetup((prev) => !prev)}
                      className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-amber-700 dark:text-amber-300 hover:underline pl-6"
                    >
                      {showDevSetup ? (
                        <>
                          Hide OAuth setup details <ChevronUp className="h-3 w-3" />
                        </>
                      ) : (
                        <>
                          View OAuth callback &amp; env keys <ChevronDown className="h-3 w-3" />
                        </>
                      )}
                    </button>

                    {showDevSetup && (
                      <div className="ml-6 rounded-xl border border-amber-200/80 dark:border-amber-500/20 bg-white/80 dark:bg-black/30 p-2.5 font-mono text-[11px] space-y-1 overflow-x-auto">
                        <div>
                          OAUTH_{unconfiguredHint.provider.toUpperCase()}_CLIENT_ID=...
                        </div>
                        <div>
                          OAUTH_{unconfiguredHint.provider.toUpperCase()}_CLIENT_SECRET=...
                        </div>
                        <div className="pt-1 text-[10px] text-slate-500 dark:text-slate-400 break-all">
                          Redirect URI: {unconfiguredHint.callbackUrl}
                        </div>
                      </div>
                    )}
                  </div>
                )}

                {error && (
                  <div className="flex items-start gap-2 rounded-2xl border border-rose-200 dark:border-rose-900/60 bg-rose-50 dark:bg-rose-950/30 p-3 text-xs text-rose-800 dark:text-rose-200">
                    <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-500" />
                    <span>{error}</span>
                  </div>
                )}

                {/* Modern Hairline Divider */}
                <div className="relative flex items-center py-0.5">
                  <div className="flex-grow border-t border-slate-200/80 dark:border-white/10" />
                  <span className="mx-3 inline-flex items-center gap-1.5 font-mono text-[10px] font-semibold uppercase tracking-widest text-slate-400 dark:text-slate-500">
                    <span>or continue with email</span>
                    {lastMethod === 'email' && (
                      <span className="rounded-full bg-slate-100 dark:bg-white/[0.07] px-1.5 py-0.5 text-[9px] lowercase tracking-normal text-slate-600 dark:text-slate-300">
                        last used
                      </span>
                    )}
                  </span>
                  <div className="flex-grow border-t border-slate-200/80 dark:border-white/10" />
                </div>

                {/* Email & Password Form */}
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
                          autoComplete="name"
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
                        autoComplete="email"
                        value={email}
                        onChange={(e) => setEmail(e.target.value)}
                        placeholder="you@example.com"
                        className="w-full rounded-full border border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#090e1c] pl-10 pr-4 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                      />
                    </div>
                  </div>

                  <div className="space-y-1.5">
                    <div className="flex items-center justify-between">
                      <label className="block text-xs font-medium text-slate-700 dark:text-slate-300">
                        Password
                      </label>
                      {mode === 'signup' && (
                        <span
                          className={`inline-flex items-center gap-1 text-[11px] font-medium ${
                            password.length >= 8
                              ? 'text-emerald-600 dark:text-emerald-400'
                              : 'text-slate-400'
                          }`}
                        >
                          {password.length >= 8 && <CheckCircle2 className="h-3 w-3" />}
                          8+ characters
                        </span>
                      )}
                    </div>
                    <div className="relative">
                      <Lock className="absolute left-3.5 top-2.5 h-4 w-4 text-slate-400" />
                      <input
                        type={showPassword ? 'text' : 'password'}
                        required
                        minLength={mode === 'signup' ? 8 : 1}
                        autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        placeholder="••••••••••••"
                        className="w-full rounded-full border border-slate-200/90 dark:border-white/10 bg-white/90 dark:bg-[#090e1c] pl-10 pr-10 py-2 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((prev) => !prev)}
                        aria-label={showPassword ? 'Hide password' : 'Show password'}
                        title={showPassword ? 'Hide password' : 'Show password'}
                        className="absolute right-2 top-1.5 inline-flex h-6 w-6 items-center justify-center rounded-full text-slate-400 hover:bg-slate-100 dark:hover:bg-white/10 hover:text-slate-600 dark:hover:text-slate-200 transition-colors"
                      >
                        {showPassword ? (
                          <EyeOff className="h-3.5 w-3.5" />
                        ) : (
                          <Eye className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>
                  </div>

                  <Button
                    type="submit"
                    loading={submitting}
                    disabled={anyBusy && !submitting}
                    className="w-full"
                    size="lg"
                  >
                    {mode === 'signin' ? 'Sign In with Email' : 'Create Account with Email'}
                  </Button>
                </form>
              </CardContent>
            </Card>
          )}

          {/* Subtle Security Trust Footer */}
          <p className="flex items-center justify-center gap-1.5 text-center text-[11px] text-slate-400 dark:text-slate-500">
            <ShieldCheck className="h-3.5 w-3.5 text-emerald-500" />
            <span>Protected with OAuth 2.0 / OIDC &amp; encrypted JWT sessions</span>
          </p>
        </div>
      </main>
    </div>
  );
}
