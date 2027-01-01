import type { BadgeVariant } from "@/components/ui/Badge";
import type { IncidentSeverity, IncidentStatus } from "@/types/incident";

export const INCIDENT_STATUS_OPTIONS: { value: IncidentStatus; label: string }[] = [
  { value: "open", label: "Open" },
  { value: "investigating", label: "Investigating" },
  { value: "resolved", label: "Resolved" },
  { value: "closed", label: "Closed" },
];

export const INCIDENT_SEVERITY_OPTIONS: {
  value: IncidentSeverity;
  label: string;
}[] = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "critical", label: "Critical" },
];

export function incidentStatusBadgeVariant(
  status: IncidentStatus | string,
): BadgeVariant {
  switch (status) {
    case "resolved":
    case "closed":
      return "success";
    case "investigating":
      return "info";
    case "open":
      return "warning";
    default:
      return "neutral";
  }
}

export function incidentSeverityBadgeVariant(
  severity: IncidentSeverity | string | null,
): BadgeVariant {
  switch (severity) {
    case "critical":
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

export function toDateTimeLocalValue(isoString: string | null | undefined): string {
  if (!isoString) return "";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "";
  const offsetMs = date.getTimezoneOffset() * 60_000;
  return new Date(date.getTime() - offsetMs).toISOString().slice(0, 16);
}

export function fromDateTimeLocalValue(localValue: string): string | null {
  const trimmed = localValue.trim();
  if (!trimmed) return null;
  const parsed = new Date(trimmed);
  if (Number.isNaN(parsed.getTime())) return null;
  return parsed.toISOString();
}
