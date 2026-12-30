import axios from 'axios';
import type {
  APIEnvelope,
  APIErrorEnvelope,
  AdminOverview,
  AdminSkillRow,
  AdminUserRow,
  AuthConfigResponse,
  AuthTokenResponse,
  GenerationLogEntry,
  HealthStatusPayload,
  OAuthAuthorizeResponse,
  OAuthProvider,
  PlatformSettings,
  SkillDraftCreate,
  SkillEvaluationReport,
  SkillEvaluationRequest,
  SkillGenerateRequest,
  SkillGenerationResponse,
  SkillRecord,
  SkillTemplate,
  SkillTemplateInput,
  SkillUpdateRequest,
  SystemArchitectureStatus,
  UsageAnalytics,
  UserPublic,
  UserQuota,
  UserRole,
} from '../types/api';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.PROD ? '/api/v1' : 'http://127.0.0.1:8000/api/v1');

const TOKEN_STORAGE_KEY = 'skillforge-auth-token';

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15000,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  const token = getStoredToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export function extractApiErrorMessage(
  err: unknown,
  fallback = 'Something went wrong. Please try again.'
): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as APIErrorEnvelope | undefined;
    if (data?.error?.message) {
      if (data.error.code === 'AI_SERVICE_NOT_CONFIGURED') {
        return 'AI generation is not yet configured by your workspace administrator.';
      }
      return data.error.message;
    }
    if (err.code === 'ECONNABORTED') {
      return 'The request took too long to complete. Please try again.';
    }
    return err.message || fallback;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return fallback;
}

export const apiService = {
  // --- Auth ---
  async getAuthConfig(): Promise<AuthConfigResponse> {
    const res = await apiClient.get<APIEnvelope<AuthConfigResponse>>('/auth/config');
    return res.data.data;
  },

  async register(payload: {
    email: string;
    full_name: string;
    password: string;
  }): Promise<AuthTokenResponse> {
    const res = await apiClient.post<APIEnvelope<AuthTokenResponse>>(
      '/auth/register',
      payload
    );
    return res.data.data;
  },

  async login(payload: { email: string; password: string }): Promise<AuthTokenResponse> {
    const res = await apiClient.post<APIEnvelope<AuthTokenResponse>>(
      '/auth/login',
      payload
    );
    return res.data.data;
  },

  async startOAuthLogin(provider: OAuthProvider): Promise<OAuthAuthorizeResponse> {
    const res = await apiClient.get<APIEnvelope<OAuthAuthorizeResponse>>(
      `/auth/oauth/${provider}/authorize`
    );
    return res.data.data;
  },

  async exchangeOAuthTicket(ticket: string): Promise<AuthTokenResponse> {
    const res = await apiClient.post<APIEnvelope<AuthTokenResponse>>(
      '/auth/oauth/exchange',
      { ticket }
    );
    return res.data.data;
  },

  async getMe(): Promise<UserPublic> {
    const res = await apiClient.get<APIEnvelope<UserPublic>>('/auth/me');
    return res.data.data;
  },

  // --- User Workspace ---
  async getWorkspaceQuota(): Promise<UserQuota> {
    const res = await apiClient.get<APIEnvelope<UserQuota>>('/workspace/quota');
    return res.data.data;
  },

  async listTemplates(): Promise<SkillTemplate[]> {
    const res = await apiClient.get<APIEnvelope<SkillTemplate[]>>('/templates');
    return res.data.data;
  },

  async listMySkills(): Promise<SkillRecord[]> {
    const res = await apiClient.get<APIEnvelope<SkillRecord[]>>('/skills?scope=mine');
    return res.data.data;
  },

  async getSkill(skillId: string): Promise<SkillRecord> {
    const res = await apiClient.get<APIEnvelope<SkillRecord>>(`/skills/${skillId}`);
    return res.data.data;
  },

  async createSkill(payload: SkillDraftCreate): Promise<SkillRecord> {
    const res = await apiClient.post<APIEnvelope<SkillRecord>>('/skills', payload);
    return res.data.data;
  },

  async updateSkill(skillId: string, payload: SkillUpdateRequest): Promise<SkillRecord> {
    const res = await apiClient.put<APIEnvelope<SkillRecord>>(`/skills/${skillId}`, payload);
    return res.data.data;
  },

  async generateSkill(payload: SkillGenerateRequest): Promise<SkillGenerationResponse> {
    const res = await apiClient.post<APIEnvelope<SkillGenerationResponse>>(
      '/skills/generate',
      payload,
      { timeout: 65000 }
    );
    return res.data.data;
  },

  async evaluateSavedSkill(
    skillId: string,
    payload: SkillEvaluationRequest
  ): Promise<SkillEvaluationReport> {
    const res = await apiClient.post<APIEnvelope<SkillEvaluationReport>>(
      `/skills/${skillId}/evaluate`,
      payload,
      { timeout: payload.include_ai_review ? 65000 : 15000 }
    );
    return res.data.data;
  },

  async evaluatePreviewSkill(
    payload: SkillEvaluationRequest
  ): Promise<SkillEvaluationReport> {
    const res = await apiClient.post<APIEnvelope<SkillEvaluationReport>>(
      '/skills/evaluate',
      payload,
      { timeout: payload.include_ai_review ? 65000 : 15000 }
    );
    return res.data.data;
  },

  async deleteSkill(skillId: string): Promise<void> {
    await apiClient.delete(`/skills/${skillId}`);
  },

  async downloadSkillZip(skillId: string, fallbackSlug: string): Promise<void> {
    const res = await apiClient.get<Blob>(`/skills/${skillId}/export`, {
      responseType: 'blob',
    });
    const disposition = res.headers['content-disposition'] as string | undefined;
    let filename = `${fallbackSlug || 'skill-package'}.zip`;
    if (disposition) {
      const match = disposition.match(/filename="?([^"]+)"?/i);
      if (match?.[1]) {
        filename = match[1];
      }
    }

    const blobUrl = window.URL.createObjectURL(res.data);
    const link = document.createElement('a');
    link.href = blobUrl;
    link.download = filename;
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.URL.revokeObjectURL(blobUrl);
  },

  // --- Admin Operations ---
  async getHealth(): Promise<HealthStatusPayload> {
    const res = await apiClient.get<APIEnvelope<HealthStatusPayload>>('/health');
    return res.data.data;
  },

  async getSystemStatus(): Promise<SystemArchitectureStatus> {
    const res = await apiClient.get<APIEnvelope<SystemArchitectureStatus>>('/system/status');
    return res.data.data;
  },

  async getAdminOverview(): Promise<AdminOverview> {
    const res = await apiClient.get<APIEnvelope<AdminOverview>>('/admin/overview');
    return res.data.data;
  },

  async getUsageAnalytics(days = 14): Promise<UsageAnalytics> {
    const res = await apiClient.get<APIEnvelope<UsageAnalytics>>(
      `/admin/analytics?days=${days}`
    );
    return res.data.data;
  },

  async listAdminUsers(): Promise<AdminUserRow[]> {
    const res = await apiClient.get<APIEnvelope<AdminUserRow[]>>('/admin/users');
    return res.data.data;
  },

  async updateUser(
    userId: string,
    payload: {
      role?: UserRole;
      is_active?: boolean;
      daily_limit?: number;
      use_default_daily_limit?: boolean;
    }
  ): Promise<UserPublic> {
    const res = await apiClient.patch<APIEnvelope<UserPublic>>(
      `/admin/users/${userId}`,
      payload
    );
    return res.data.data;
  },

  async listAdminSkills(search = '', category = ''): Promise<AdminSkillRow[]> {
    const params = new URLSearchParams();
    if (search) params.set('search', search);
    if (category && category !== 'all') params.set('category', category);
    const qs = params.toString();
    const res = await apiClient.get<APIEnvelope<AdminSkillRow[]>>(
      `/admin/skills${qs ? `?${qs}` : ''}`
    );
    return res.data.data;
  },

  async moderateDeleteSkill(skillId: string): Promise<void> {
    await apiClient.delete(`/admin/skills/${skillId}`);
  },

  async listAdminTemplates(): Promise<SkillTemplate[]> {
    const res = await apiClient.get<APIEnvelope<SkillTemplate[]>>('/admin/templates');
    return res.data.data;
  },

  async createAdminTemplate(payload: SkillTemplateInput): Promise<SkillTemplate> {
    const res = await apiClient.post<APIEnvelope<SkillTemplate>>(
      '/admin/templates',
      payload
    );
    return res.data.data;
  },

  async updateAdminTemplate(
    templateId: string,
    payload: Partial<SkillTemplateInput>
  ): Promise<SkillTemplate> {
    const res = await apiClient.put<APIEnvelope<SkillTemplate>>(
      `/admin/templates/${templateId}`,
      payload
    );
    return res.data.data;
  },

  async deleteAdminTemplate(templateId: string): Promise<void> {
    await apiClient.delete(`/admin/templates/${templateId}`);
  },

  async getPlatformSettings(): Promise<PlatformSettings> {
    const res = await apiClient.get<APIEnvelope<PlatformSettings>>('/admin/settings');
    return res.data.data;
  },

  async updatePlatformSettings(
    payload: Partial<PlatformSettings>
  ): Promise<PlatformSettings> {
    const res = await apiClient.put<APIEnvelope<PlatformSettings>>(
      '/admin/settings',
      payload
    );
    return res.data.data;
  },

  async listGenerationLogs(status = 'all', limit = 100): Promise<GenerationLogEntry[]> {
    const qs =
      status && status !== 'all'
        ? `?status=${encodeURIComponent(status)}&limit=${limit}`
        : `?limit=${limit}`;
    const res = await apiClient.get<APIEnvelope<GenerationLogEntry[]>>(
      `/admin/logs${qs}`
    );
    return res.data.data;
  },
};
