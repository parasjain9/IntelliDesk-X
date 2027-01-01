import { apiClient } from "@/api/client";
import type {
  IncidentCreateRequest,
  IncidentDetailResponse,
  IncidentResponse,
  IncidentSeverity,
  IncidentStatus,
  IncidentSummaryResponse,
  IncidentUpdateRequest,
} from "@/types/incident";
import type { TicketResponse } from "@/types/ticket";

export interface ListIncidentsParams {
  skip?: number;
  limit?: number;
  status?: IncidentStatus;
  severity?: IncidentSeverity;
  q?: string;
}

export interface IncidentListResult {
  items: IncidentResponse[];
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

export const incidentsApi = {
  async list(params: ListIncidentsParams = {}): Promise<IncidentResponse[]> {
    const { data } = await apiClient.get<IncidentResponse[]>("/api/v1/incidents", {
      params,
    });
    return data;
  },

  async listWithTotal(
    params: ListIncidentsParams = {},
  ): Promise<IncidentListResult> {
    const response = await apiClient.get<IncidentResponse[]>("/api/v1/incidents", {
      params,
    });
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },

  async summary(): Promise<IncidentSummaryResponse> {
    const { data } = await apiClient.get<IncidentSummaryResponse>(
      "/api/v1/incidents/summary",
    );
    return data;
  },

  async getById(incidentId: number): Promise<IncidentDetailResponse> {
    const { data } = await apiClient.get<IncidentDetailResponse>(
      `/api/v1/incidents/${incidentId}`,
    );
    return data;
  },

  async create(payload: IncidentCreateRequest): Promise<IncidentResponse> {
    const { data } = await apiClient.post<IncidentResponse>(
      "/api/v1/incidents",
      payload,
    );
    return data;
  },

  async update(
    incidentId: number,
    payload: IncidentUpdateRequest,
  ): Promise<IncidentResponse> {
    const { data } = await apiClient.patch<IncidentResponse>(
      `/api/v1/incidents/${incidentId}`,
      payload,
    );
    return data;
  },

  async remove(incidentId: number): Promise<void> {
    await apiClient.delete(`/api/v1/incidents/${incidentId}`);
  },

  async listTickets(
    incidentId: number,
    params: { skip?: number; limit?: number } = {},
  ): Promise<TicketResponse[]> {
    const { data } = await apiClient.get<TicketResponse[]>(
      `/api/v1/incidents/${incidentId}/tickets`,
      { params },
    );
    return data;
  },

  async linkTicket(
    incidentId: number,
    ticketId: number,
  ): Promise<TicketResponse> {
    const { data } = await apiClient.post<TicketResponse>(
      `/api/v1/incidents/${incidentId}/tickets/${ticketId}`,
    );
    return data;
  },

  async unlinkTicket(incidentId: number, ticketId: number): Promise<void> {
    await apiClient.delete(
      `/api/v1/incidents/${incidentId}/tickets/${ticketId}`,
    );
  },
};
