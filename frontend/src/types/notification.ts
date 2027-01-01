export type NotificationCategory = "ticket" | "incident" | "system";
export type NotificationEntityType = "ticket" | "incident";

export interface NotificationResponse {
  id: number;
  recipient_id: number;
  actor_id: number | null;
  category: NotificationCategory;
  event_type: string;
  title: string;
  message: string;
  entity_type: NotificationEntityType | null;
  entity_id: number | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface UnreadCountResponse {
  unread_count: number;
}

export interface MarkAllReadResponse {
  updated_count: number;
}

export interface ActivityLogResponse {
  id: number;
  actor_id: number | null;
  actor_role: string | null;
  category: NotificationCategory;
  action: string;
  summary: string;
  entity_type: NotificationEntityType | null;
  entity_id: number | null;
  event_metadata: Record<string, unknown>;
  created_at: string;
}
