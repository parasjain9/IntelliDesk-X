import { apiClient } from "@/api/client";
import type {
  TicketCreateRequest,
  TicketPriority,
  TicketResponse,
  TicketStatus,
  TicketSummaryResponse,
  TicketUpdateRequest,
} from "@/types/ticket";

export interface ListTicketsParams {
  skip?: number;
  limit?: number;
  status?: TicketStatus;
  priority?: TicketPriority;
  queue?: string;
  q?: string;
}

export interface TicketListResult {
  items: TicketResponse[];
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

export const ticketsApi = {
  async list(params: ListTicketsParams = {}): Promise<TicketResponse[]> {
    const { data } = await apiClient.get<TicketResponse[]>("/api/v1/tickets", {
      params,
    });
    return data;
  },

  async listWithTotal(params: ListTicketsParams = {}): Promise<TicketListResult> {
    const response = await apiClient.get<TicketResponse[]>("/api/v1/tickets", {
      params,
    });
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },

  async summary(): Promise<TicketSummaryResponse> {
    const { data } = await apiClient.get<TicketSummaryResponse>(
      "/api/v1/tickets/summary",
    );
    return data;
  },

  async getById(ticketId: number): Promise<TicketResponse> {
    const { data } = await apiClient.get<TicketResponse>(
      `/api/v1/tickets/${ticketId}`,
    );
    return data;
  },

  async create(payload: TicketCreateRequest): Promise<TicketResponse> {
    const { data } = await apiClient.post<TicketResponse>(
      "/api/v1/tickets",
      payload,
    );
    return data;
  },

  async update(
    ticketId: number,
    payload: TicketUpdateRequest,
  ): Promise<TicketResponse> {
    const { data } = await apiClient.patch<TicketResponse>(
      `/api/v1/tickets/${ticketId}`,
      payload,
    );
    return data;
  },

  async remove(ticketId: number): Promise<void> {
    await apiClient.delete(`/api/v1/tickets/${ticketId}`);
  },

  async assign(
    ticketId: number,
    assignedToId: number | null,
  ): Promise<TicketResponse> {
    const { data } = await apiClient.patch<TicketResponse>(
      `/api/v1/tickets/${ticketId}/assign`,
      { assigned_to_id: assignedToId },
    );
    return data;
  },
};
