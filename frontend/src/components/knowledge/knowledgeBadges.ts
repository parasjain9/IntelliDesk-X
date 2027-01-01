import type { BadgeVariant } from "@/components/ui/Badge";
import type {
  KnowledgeDocumentSort,
  KnowledgeDocumentStatus,
  KnowledgeSourceType,
} from "@/types/knowledge";

export const DOCUMENT_STATUS_OPTIONS: {
  value: KnowledgeDocumentStatus;
  label: string;
}[] = [
  { value: "queued", label: "Queued" },
  { value: "processing", label: "Processing" },
  { value: "completed", label: "Completed" },
  { value: "failed", label: "Failed" },
];

export const DOCUMENT_SORT_OPTIONS: {
  value: KnowledgeDocumentSort;
  label: string;
}[] = [
  { value: "newest", label: "Newest first" },
  { value: "oldest", label: "Oldest first" },
  { value: "title", label: "Title (A–Z)" },
  { value: "size", label: "Largest first" },
];

export const KNOWLEDGE_SOURCE_OPTIONS: {
  value: KnowledgeSourceType;
  label: string;
}[] = [
  { value: "knowledge_document", label: "Documents" },
  { value: "ticket_resolution", label: "Ticket Resolutions" },
  { value: "incident", label: "Incidents" },
];

export function documentStatusBadgeVariant(
  status: KnowledgeDocumentStatus | string,
): BadgeVariant {
  switch (status) {
    case "completed":
      return "success";
    case "processing":
      return "info";
    case "queued":
      return "warning";
    case "failed":
      return "danger";
    default:
      return "neutral";
  }
}

export function sourceTypeBadgeVariant(sourceType: string): BadgeVariant {
  switch (sourceType) {
    case "knowledge_document":
      return "accent";
    case "ticket_resolution":
      return "success";
    case "incident":
      return "warning";
    default:
      return "neutral";
  }
}

export function formatBytes(bytes: number): string {
  if (!Number.isFinite(bytes) || bytes < 0) return "—";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
