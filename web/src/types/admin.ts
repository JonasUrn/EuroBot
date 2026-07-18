import type { PlanType } from './auth';

export interface AdminLoginRequest {
  email: string;
  password: string;
}

export interface AdminAuthResponse {
  access_token: string;
  token_type: 'bearer';
}

export interface AdminIdentity {
  email: string;
  exp: number;
}

export interface EnterpriseSummary {
  id: string;
  name: string;
  email: string;
  owner_email: string | null;
  plan_type: PlanType;
  created_at: string;
  user_count: number;
  conversation_count: number;
  document_count: number;
  storage_used_bytes: number;
  usage_embedding_cost: number;
  usage_reply_cost: number;
  has_openai_key: boolean;
}

export interface EnterpriseDetail extends EnterpriseSummary {
  privacy_accepted_at: string | null;
  privacy_version: string | null;
}

export interface CascadeDeleteResponse {
  enterprise_id: string;
  deleted: Record<string, number>;
  already_deleted: boolean;
}

export interface SignupCode {
  id: string;
  code_prefix: string;
  created_at: string;
  created_by_email: string;
  expires_at: string;
  used_at: string | null;
  used_for_enterprise_id: string | null;
  used_for_email: string | null;
  notes: string | null;
  max_active_companies_override: boolean;
}

export interface SignupCodeWithRaw extends SignupCode {
  code: string;
}

export interface CreateSignupCodeRequest {
  notes?: string | null;
  max_active_companies_override?: boolean;
}

export type SignupCodeStatus = 'all' | 'active' | 'used' | 'expired';
