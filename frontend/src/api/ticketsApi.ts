import { apiClient } from "@/api/client";
import type { TicketPriority, TicketResponse, TicketStatus } from "@/types/ticket";

export interface ListTicketsParams {
  skip?: number;
  limit?: number;
  status?: TicketStatus;
  priority?: TicketPriority;
  queue?: string;
}

export const ticketsApi = {
  async list(params: ListTicketsParams = {}): Promise<TicketResponse[]> {
    const { data } = await apiClient.get<TicketResponse[]>("/api/v1/tickets", {
      params,
    });
    return data;
  },
};
