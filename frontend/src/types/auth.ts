export type UserRole = "customer" | "agent" | "admin";

export interface UserResponse {
  id: number;
  full_name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  is_email_verified?: boolean;
  email_verified_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface RegisterResponse extends UserResponse {
  requires_email_verification: boolean;
  message: string;
  resend_cooldown_seconds: number | null;
}

export interface UserLoginRequest {
  email: string;
  password: string;
}

export interface UserRegisterRequest {
  full_name: string;
  email: string;
  password: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in: number;
  user: UserResponse;
}

export interface VerifyEmailRequest {
  email: string;
  otp_code: string;
}

export interface VerifyEmailResponse {
  message: string;
  email: string;
  is_email_verified: boolean;
  email_verified_at: string;
}

export interface ResendVerificationOTPRequest {
  email: string;
}

export interface ResendVerificationOTPResponse {
  message: string;
  resend_cooldown_seconds: number;
}

export interface ForgotPasswordRequest {
  email: string;
}

export interface ForgotPasswordResponse {
  message: string;
}

export interface ResetPasswordRequest {
  token: string;
  new_password: string;
}

export interface ResetPasswordResponse {
  message: string;
}

export interface LogoutResponse {
  message: string;
}

export interface ChangePasswordRequest {
  current_password: string;
  new_password: string;
}

export interface ChangePasswordResponse {
  message: string;
}
