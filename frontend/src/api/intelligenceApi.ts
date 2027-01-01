import { apiClient } from "@/api/client";
import type {
  IncidentDiscoveryRequest,
  IncidentDiscoveryResponse,
  IntelligenceOverviewResponse,
  IntelligenceRequest,
  IntelligenceResponse,
} from "@/types/intelligence";

export const intelligenceApi = {
  async overview(): Promise<IntelligenceOverviewResponse> {
    const { data } = await apiClient.get<IntelligenceOverviewResponse>(
      "/api/v1/intelligence/overview",
    );
    return data;
  },

  async analyze(payload: IntelligenceRequest): Promise<IntelligenceResponse> {
    // Unified analysis runs multiple ML/RAG services concurrently and may take longer.
    const { data } = await apiClient.post<IntelligenceResponse>(
      "/api/v1/intelligence/analyze",
      payload,
      { timeout: 60_000 },
    );
    return data;
  },

  async discoverIncidents(
    payload: IncidentDiscoveryRequest,
  ): Promise<IncidentDiscoveryResponse> {
    const { data } = await apiClient.post<IncidentDiscoveryResponse>(
      "/api/v1/incidents/discover",
      payload,
      { timeout: 90_000 },
    );
    return data;
  },
};
