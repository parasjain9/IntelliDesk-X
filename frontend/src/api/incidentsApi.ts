import { apiClient } from "@/api/client";
import type { IncidentResponse, IncidentSeverity, IncidentStatus } from "@/types/incident";

export interface ListIncidentsParams {
  skip?: number;
  limit?: number;
  status?: IncidentStatus;
  severity?: IncidentSeverity;
}

export const incidentsApi = {
  async list(params: ListIncidentsParams = {}): Promise<IncidentResponse[]> {
    const { data } = await apiClient.get<IncidentResponse[]>("/api/v1/incidents", {
      params,
    });
    return data;
  },
};
