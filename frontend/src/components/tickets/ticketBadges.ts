import type { BadgeVariant } from "@/components/ui/Badge";
import type { TicketPriority, TicketStatus } from "@/types/ticket";

export const TICKET_STATUS_OPTIONS: { value: TicketStatus; label: string }[] = [
  { value: "open", label: "Open" },
  { value: "in_progress", label: "In Progress" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];

export const TICKET_PRIORITY_OPTIONS: { value: TicketPriority; label: string }[] = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "urgent", label: "Urgent" },
];

export const COMMON_QUEUE_SUGGESTIONS = [
  "Technical Support",
  "IT Support",
  "Billing and Payments",
  "Customer Service",
  "Product Support",
  "General Inquiry",
  "Sales and Pre-Sales",
  "Returns and Exchanges",
  "Service Outages and Maintenance",
  "Human Resources",
];

export function ticketStatusBadgeVariant(status: TicketStatus | string): BadgeVariant {
  switch (status) {
    case "resolved":
    case "closed":
      return "success";
    case "in_progress":
      return "info";
    case "open":
      return "warning";
    default:
      return "neutral";
  }
}

export function ticketPriorityBadgeVariant(
  priority: TicketPriority | string | null,
): BadgeVariant {
  switch (priority) {
    case "urgent":
    case "high":
      return "danger";
    case "medium":
      return "warning";
    case "low":
      return "neutral";
    default:
      return "neutral";
  }
}
