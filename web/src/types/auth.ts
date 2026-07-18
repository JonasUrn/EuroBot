export type UserRole = 'admin' | 'employee' | 'user' | 'owner' | 'anonymous';
export type PlanType = 'trial' | 'byok';
export type UserStatus = 'active' | 'pending';

export interface User {
  id: string;
  email: string;
  role: UserRole;
  enterprise_id: string | null;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  company_name: string;
  admin_email: string;
  admin_password: string;
  plan_type: PlanType;
  encrypted_openai_api_key?: string | null;
  privacy_accepted: boolean;
  signup_code: string;
}

export interface CustomerRegisterRequest {
  email: string;
  password: string;
  privacy_accepted: boolean;
}

export interface AuthResponse {
  access_token: string;
  token_type: 'bearer';
}

export interface OrgUser {
  id: string;
  email: string;
  role: UserRole;
  status: UserStatus;
  enterprise_id: string;
  created_at: string;
  updated_at: string;
}

export interface CreateUserRequest {
  email: string;
  role: UserRole;
  enterprise_id: string;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface PasswordChangeRequest {
  token: string;
  password: string;
  privacy_accepted?: boolean;
}
