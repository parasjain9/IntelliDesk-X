import { apiClient } from "@/api/client";
import type { UserResponse, UserRole } from "@/types/auth";

export interface ListUsersParams {
  skip?: number;
  limit?: number;
  q?: string;
  role?: UserRole;
  is_active?: boolean;
}

export interface UserListResult {
  items: UserResponse[];
  total: number | null;
}

function parseTotalCountHeader(headers: unknown): number | null {
  if (!headers || typeof headers !== "object") return null;
  const record = headers as Record<string, unknown>;
  const raw = record["x-total-count"] ?? record["X-Total-Count"];
  if (typeof raw === "string") {
    const parsed = Number.parseInt(raw, 10);
    return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
  }
  if (typeof raw === "number" && Number.isFinite(raw) && raw >= 0) {
    return raw;
  }
  return null;
}

export const usersApi = {
  async list(params: ListUsersParams = {}): Promise<UserListResult> {
    const response = await apiClient.get<UserResponse[]>("/api/v1/users", {
      params,
    });
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },

  async getById(userId: number): Promise<UserResponse> {
    const { data } = await apiClient.get<UserResponse>(`/api/v1/users/${userId}`);
    return data;
  },

  async updateRole(userId: number, role: UserRole): Promise<UserResponse> {
    const { data } = await apiClient.patch<UserResponse>(
      `/api/v1/users/${userId}/role`,
      { role },
    );
    return data;
  },

  async updateStatus(
    userId: number,
    isActive: boolean,
  ): Promise<UserResponse> {
    const { data } = await apiClient.patch<UserResponse>(
      `/api/v1/users/${userId}/status`,
      { is_active: isActive },
    );
    return data;
  },
};
