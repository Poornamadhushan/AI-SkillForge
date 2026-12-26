import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from 'react';
import { apiService, getStoredToken, setStoredToken } from '../services/api';
import type { OAuthProvider, UserPublic } from '../types/api';

export type LastAuthMethod = 'email' | OAuthProvider;

const LAST_AUTH_METHOD_KEY = 'skillforge-last-auth-method';

export function getLastAuthMethod(): LastAuthMethod | null {
  const raw = localStorage.getItem(LAST_AUTH_METHOD_KEY);
  if (raw === 'email' || raw === 'google' || raw === 'github' || raw === 'linkedin') {
    return raw;
  }
  return null;
}

function setLastAuthMethod(method: LastAuthMethod): void {
  localStorage.setItem(LAST_AUTH_METHOD_KEY, method);
}

interface AuthContextValue {
  user: UserPublic | null;
  loading: boolean;
  isAuthenticated: boolean;
  isAdmin: boolean;
  login: (email: string, password: string) => Promise<UserPublic>;
  register: (email: string, fullName: string, password: string) => Promise<UserPublic>;
  startOAuth: (provider: OAuthProvider) => Promise<void>;
  completeOAuthTicket: (ticket: string, provider?: string | null) => Promise<UserPublic>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserPublic | null>(null);
  const [loading, setLoading] = useState<boolean>(true);

  const refreshUser = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }

    try {
      const me = await apiService.getMe();
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string): Promise<UserPublic> => {
    const res = await apiService.login({ email, password });
    setStoredToken(res.access_token);
    setLastAuthMethod('email');
    setUser(res.user);
    return res.user;
  };

  const register = async (
    email: string,
    fullName: string,
    password: string
  ): Promise<UserPublic> => {
    const res = await apiService.register({
      email,
      full_name: fullName,
      password,
    });
    setStoredToken(res.access_token);
    setLastAuthMethod('email');
    setUser(res.user);
    return res.user;
  };

  const startOAuth = async (provider: OAuthProvider): Promise<void> => {
    const res = await apiService.startOAuthLogin(provider);
    window.location.assign(res.authorization_url);
  };

  const completeOAuthTicket = useCallback(
    async (ticket: string, provider?: string | null): Promise<UserPublic> => {
      const res = await apiService.exchangeOAuthTicket(ticket);
      setStoredToken(res.access_token);
      if (provider === 'google' || provider === 'github' || provider === 'linkedin') {
        setLastAuthMethod(provider);
      }
      setUser(res.user);
      return res.user;
    },
    []
  );

  const logout = () => {
    setStoredToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        loading,
        isAuthenticated: Boolean(user),
        isAdmin: user?.role === 'admin',
        login,
        register,
        startOAuth,
        completeOAuthTicket,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
