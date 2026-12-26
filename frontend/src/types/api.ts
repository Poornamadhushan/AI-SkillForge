export interface APIEnvelope<T> {
  success: boolean;
  data: T;
  timestamp: string;
}

export interface APIErrorEnvelope {
  success: false;
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
    request_id?: string;
  };
}

export type UserRole = 'user' | 'admin';
export type OAuthProvider = 'google' | 'github' | 'linkedin';

export interface UserPublic {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  daily_limit?: number | null;
  avatar_url?: string | null;
  auth_providers?: string[];
  created_at: string;
  updated_at: string;
}

export interface AuthTokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
  user: UserPublic;
}

export interface OAuthProviderStatus {
  provider: OAuthProvider;
  label: string;
  enabled: boolean;
  callback_url: string;
}

export interface OAuthAuthorizeResponse {
  provider: OAuthProvider;
  authorization_url: string;
}

export interface AuthConfigResponse {
  signups_enabled: boolean;
  first_user_setup: boolean;
  oauth_providers?: Record<OAuthProvider, OAuthProviderStatus>;
}

export interface UserQuota {
  daily_limit: number;
  used_today: number;
  remaining: number;
  resets_at: string;
  generation_available: boolean;
  unavailable_reason?: string | null;
  ai_review_enabled: boolean;
  announcement: string;
}

export type InstructionsStyle = 'concise' | 'step_by_step' | 'strict_spec';

export interface SkillTemplate {
  id: string;
  title: string;
  category: string;
  icon: string;
  summary: string;
  description: string;
  objective: string;
  target_environment: string;
  capabilities: string[];
  input_requirements: string;
  expected_output_format: string;
  constraints: string;
  security_requirements: string;
  instructions_style: InstructionsStyle;
  is_active: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface SkillTemplateInput {
  title: string;
  category: string;
  icon?: string;
  summary: string;
  description: string;
  objective?: string;
  target_environment?: string;
  capabilities?: string[];
  input_requirements?: string;
  expected_output_format?: string;
  constraints?: string;
  security_requirements?: string;
  instructions_style?: InstructionsStyle;
  is_active?: boolean;
  sort_order?: number;
}

export interface PlatformSettings {
  signups_enabled: boolean;
  default_daily_generation_limit: number;
  max_completion_tokens: number;
  ai_review_enabled: boolean;
  announcement: string;
}

export interface AdminOverview {
  total_users: number;
  active_users: number;
  new_users_7d: number;
  total_skills: number;
  generations_today: number;
  failures_today: number;
  generations_7d: number;
  tokens_today: number;
  cost_today_usd: number;
  tokens_30d: number;
  cost_30d_usd: number;
  ai_configured: boolean;
  signups_enabled: boolean;
  cost_is_estimate: boolean;
}

export interface DailyUsagePoint {
  date: string;
  generations: number;
  failures: number;
  evaluations: number;
  tokens: number;
  cost_usd: number;
}

export interface UserUsageRow {
  user_id?: string | null;
  email: string;
  full_name: string;
  generations: number;
  failures: number;
  tokens: number;
  cost_usd: number;
}

export interface UsageAnalytics {
  days: number;
  series: DailyUsagePoint[];
  top_users: UserUsageRow[];
  total_generations: number;
  total_failures: number;
  total_tokens: number;
  total_cost_usd: number;
  cost_is_estimate: boolean;
}

export interface GenerationLogEntry {
  id: number;
  recorded_at: string;
  request_id: string;
  user_id?: string | null;
  user_email?: string | null;
  request_type: string;
  status: 'success' | 'failed' | string;
  skill_name?: string | null;
  deployment: string;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  estimated_cost_usd?: number | null;
  latency_ms?: number | null;
  error_code?: string | null;
  error_message?: string | null;
}

export interface AdminUserRow {
  id: string;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  daily_limit?: number | null;
  effective_daily_limit: number;
  skills_count: number;
  generations_today: number;
  total_generations: number;
  created_at: string;
  updated_at: string;
}

export interface StorageHealth {
  backend: string;
  status: string;
  connected: boolean;
  details: Record<string, unknown>;
}

export interface FoundryClientStatus {
  provider: string;
  configured: boolean;
  live_execution_enabled: boolean;
  auth_mode: string;
  project_name: string;
  api_version: string;
  default_deployment: string;
  missing_fields: string[];
}

export interface HealthStatusPayload {
  status: string;
  service: string;
  version: string;
  environment: string;
  uptime_seconds: number;
  storage: StorageHealth;
  ai_integration: FoundryClientStatus;
}

export interface PromptMetadata {
  name: string;
  version: string;
  description: string;
  filename: string;
}

export interface TokenUsageSummary {
  tracking_enabled: boolean;
  total_requests: number;
  requests_with_usage: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_tokens: number;
  total_estimated_cost_usd: number;
  cost_is_estimate: boolean;
}

export interface SystemArchitectureStatus {
  app_name: string;
  version: string;
  environment: string;
  api_prefix: string;
  storage: StorageHealth;
  ai_integration: FoundryClientStatus;
  prompt_templates_count: number;
  prompt_templates: PromptMetadata[];
  token_usage: TokenUsageSummary;
  capabilities: {
    api_versioning: string;
    storage_adapters: string[];
    ai_provider: string;
    live_ai_calls_enabled: boolean;
    rbac_enabled?: boolean;
    rate_limiting_enabled?: boolean;
  };
}

export interface SkillFile {
  path: string;
  content: string;
  language: string;
  description: string;
}

export interface SkillPackageMetadata {
  slug: string;
  version: string;
  target_environment: string;
  instructions_style: InstructionsStyle;
  capabilities: string[];
  inputs: string[];
  outputs: string[];
  constraints: string[];
  security_guardrails: string[];
  tags: string[];
}

export interface SkillGenerationMetadata {
  provider: string;
  deployment: string;
  model?: string | null;
  prompt_name: string;
  prompt_version: string;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  estimated_cost_usd?: number | null;
  cost_is_estimate: boolean;
  latency_ms?: number | null;
  generated_at: string;
}

export interface SkillRecord {
  id: string;
  owner_id?: string | null;
  name: string;
  slug: string;
  category: string;
  description: string;
  objective: string;
  status: 'draft' | 'generated' | 'edited' | string;
  metadata?: SkillPackageMetadata | null;
  files: SkillFile[];
  generation_metadata?: SkillGenerationMetadata | null;
  created_at: string;
  updated_at: string;
}

export interface AdminSkillRow extends SkillRecord {
  owner_email?: string | null;
  owner_name?: string | null;
}

export interface SkillDraftCreate {
  name: string;
  category: string;
  description: string;
  objective?: string;
  status?: string;
  metadata?: SkillPackageMetadata | null;
  files?: SkillFile[];
  generation_metadata?: SkillGenerationMetadata | null;
}

export interface SkillGenerateRequest {
  name: string;
  category: string;
  objective: string;
  description: string;
  target_environment: string;
  capabilities: string[];
  input_requirements: string;
  expected_output_format: string;
  constraints: string;
  security_requirements: string;
  instructions_style: InstructionsStyle;
  save: boolean;
}

export interface SkillGenerationResponse {
  saved: boolean;
  skill: SkillRecord;
}

export interface SkillUpdateRequest {
  name?: string;
  category?: string;
  description?: string;
  objective?: string;
  status?: 'draft' | 'generated' | 'edited';
  metadata?: SkillPackageMetadata;
  files?: SkillFile[];
}

export interface EvaluationCheck {
  check_id: string;
  label: string;
  passed: boolean;
  severity: 'error' | 'warning' | 'info';
  message: string;
}

export interface AISkillReview {
  overall_score: number;
  clarity_score: number;
  determinism_score: number;
  safety_score: number;
  testability_score: number;
  strengths: string[];
  issues: string[];
  recommendations: string[];
  deployment: string;
  prompt_tokens?: number | null;
  completion_tokens?: number | null;
  total_tokens?: number | null;
  estimated_cost_usd?: number | null;
}

export interface SkillEvaluationRequest {
  include_ai_review: boolean;
  name?: string;
  description?: string;
  files?: SkillFile[];
}

export interface SkillEvaluationReport {
  skill_id?: string | null;
  skill_name: string;
  overall_status: 'pass' | 'needs_improvement' | 'fail';
  deterministic_score: number;
  checks_passed: number;
  checks_total: number;
  checks: EvaluationCheck[];
  ai_review?: AISkillReview | null;
  evaluated_at: string;
}
