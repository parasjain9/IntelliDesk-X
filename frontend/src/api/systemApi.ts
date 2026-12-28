import { apiClient } from "@/api/client";
import type { HealthResponse, RootInfoResponse } from "@/types/api";

export const systemApi = {
  async getHealth(): Promise<HealthResponse> {
    const { data } = await apiClient.get<HealthResponse>("/health");
    return data;
  },

  async getRootInfo(): Promise<RootInfoResponse> {
    const { data } = await apiClient.get<RootInfoResponse>("/");
    return data;
  },
};
