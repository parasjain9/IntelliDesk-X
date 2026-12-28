import { apiClient } from "@/api/client";
import type {
  TokenResponse,
  UserLoginRequest,
  UserRegisterRequest,
  UserResponse,
} from "@/types/auth";

export const authApi = {
  async login(payload: UserLoginRequest): Promise<TokenResponse> {
    const { data } = await apiClient.post<TokenResponse>("/api/v1/auth/login", payload);
    return data;
  },

  async register(payload: UserRegisterRequest): Promise<UserResponse> {
    const { data } = await apiClient.post<UserResponse>("/api/v1/auth/register", payload);
    return data;
  },

  async me(): Promise<UserResponse> {
    const { data } = await apiClient.get<UserResponse>("/api/v1/auth/me");
    return data;
  },
};
