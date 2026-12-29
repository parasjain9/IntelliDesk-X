import { apiClient } from "@/api/client";
import type {
  ForgotPasswordRequest,
  ForgotPasswordResponse,
  RegisterResponse,
  ResendVerificationOTPRequest,
  ResendVerificationOTPResponse,
  ResetPasswordRequest,
  ResetPasswordResponse,
  TokenResponse,
  UserLoginRequest,
  UserRegisterRequest,
  UserResponse,
  VerifyEmailRequest,
  VerifyEmailResponse,
} from "@/types/auth";

export const authApi = {
  async login(payload: UserLoginRequest): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>("/api/v1/auth/login", payload);
    return data;
  },

  async register(payload: UserRegisterRequest): Promise<RegisterResponse> {
    const { data } = await apiClient.post<RegisterResponse>(
      "/api/v1/auth/register",
      payload,
    );
    return data;
  },

  async verifyEmail(payload: VerifyEmailRequest): Promise<VerifyEmailResponse> {
    const { data } = await apiClient.post<VerifyEmailResponse>(
      "/api/v1/auth/verify-email",
      payload,
    );
    return data;
  },

  async resendVerificationOtp(
    payload: ResendVerificationOTPRequest,
  ): Promise<ResendVerificationOTPResponse> {
    const { data } = await apiClient.post<ResendVerificationOTPResponse>(
      "/api/v1/auth/resend-verification-otp",
      payload,
    );
    return data;
  },

  async forgotPassword(payload: ForgotPasswordRequest): Promise<ForgotPasswordResponse> {
    const { data } = await apiClient.post<ForgotPasswordResponse>(
      "/api/v1/auth/forgot-password",
      payload,
    );
    return data;
  },

  async resetPassword(payload: ResetPasswordRequest): Promise<ResetPasswordResponse> {
    const { data } = await apiClient.post<ResetPasswordResponse>(
      "/api/v1/auth/reset-password",
      payload,
    );
    return data;
  },

  async me(): Promise<UserResponse> {
    const { data } = await apiClient.get<UserResponse>("/api/v1/auth/me");
    return data;
  },
};
