import { apiClient } from "@/api/client";
import type {
  ActivityLogResponse,
  MarkAllReadResponse,
  NotificationCategory,
  NotificationEntityType,
  NotificationResponse,
  UnreadCountResponse,
} from "@/types/notification";

export interface ListNotificationsParams {
  skip?: number;
  limit?: number;
  unread_only?: boolean;
  category?: NotificationCategory;
}

export interface ListActivityParams {
  skip?: number;
  limit?: number;
  category?: NotificationCategory;
  entity_type?: NotificationEntityType;
}

export interface PagedResult<T> {
  items: T[];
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

export const notificationsApi = {
  async list(
    params: ListNotificationsParams = {},
  ): Promise<PagedResult<NotificationResponse>> {
    const response = await apiClient.get<NotificationResponse[]>(
      "/api/v1/notifications",
      { params },
    );
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },

  async unreadCount(): Promise<number> {
    const { data } = await apiClient.get<UnreadCountResponse>(
      "/api/v1/notifications/unread-count",
    );
    return data.unread_count;
  },

  async markRead(notificationId: number): Promise<NotificationResponse> {
    const { data } = await apiClient.patch<NotificationResponse>(
      `/api/v1/notifications/${notificationId}/read`,
    );
    return data;
  },

  async markAllRead(): Promise<number> {
    const { data } = await apiClient.post<MarkAllReadResponse>(
      "/api/v1/notifications/read-all",
    );
    return data.updated_count;
  },

  async listActivity(
    params: ListActivityParams = {},
  ): Promise<PagedResult<ActivityLogResponse>> {
    const response = await apiClient.get<ActivityLogResponse[]>(
      "/api/v1/activity",
      { params },
    );
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },
};
