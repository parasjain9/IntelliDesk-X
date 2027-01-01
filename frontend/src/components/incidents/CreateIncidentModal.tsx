import { AlertCircle } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { incidentsApi } from "@/api/incidentsApi";
import {
  INCIDENT_SEVERITY_OPTIONS,
  INCIDENT_STATUS_OPTIONS,
  fromDateTimeLocalValue,
} from "@/components/incidents/incidentBadges";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import type { ApiError } from "@/types/api";
import type {
  IncidentResponse,
  IncidentSeverity,
  IncidentStatus,
} from "@/types/incident";

interface CreateIncidentModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (incident: IncidentResponse) => void;
}

interface FieldErrors {
  title?: string;
  clusterLabel?: string;
  timestamps?: string;
}

export function CreateIncidentModal({
  isOpen,
  onClose,
  onCreated,
}: CreateIncidentModalProps) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [status, setStatus] = useState<IncidentStatus>("open");
  const [severity, setSeverity] = useState<IncidentSeverity | "">("");
  const [clusterLabel, setClusterLabel] = useState("");
  const [firstSeenAt, setFirstSeenAt] = useState("");
  const [lastSeenAt, setLastSeenAt] = useState("");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setTitle("");
      setDescription("");
      setStatus("open");
      setSeverity("");
      setClusterLabel("");
      setFirstSeenAt("");
      setLastSeenAt("");
      setFieldErrors({});
      setApiError(null);
      setSubmitting(false);
    }
  }, [isOpen]);

  function validate(): FieldErrors {
    const errors: FieldErrors = {};
    const trimmedTitle = title.trim();

    if (!trimmedTitle) {
      errors.title = "Title is required.";
    } else if (trimmedTitle.length > 255) {
      errors.title = "Title must be 255 characters or fewer.";
    }

    if (clusterLabel.trim()) {
      const parsed = Number(clusterLabel.trim());
      if (!Number.isInteger(parsed)) {
        errors.clusterLabel = "Cluster label must be a whole integer.";
      }
    }

    const firstIso = fromDateTimeLocalValue(firstSeenAt);
    const lastIso = fromDateTimeLocalValue(lastSeenAt);
    if (firstIso && lastIso && new Date(lastIso) < new Date(firstIso)) {
      errors.timestamps = "Last seen time cannot be earlier than first seen time.";
    }

    return errors;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApiError(null);

    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    const firstIso = fromDateTimeLocalValue(firstSeenAt);
    const lastIso = fromDateTimeLocalValue(lastSeenAt);
    const parsedCluster = clusterLabel.trim()
      ? Number.parseInt(clusterLabel.trim(), 10)
      : null;

    setSubmitting(true);
    try {
      const created = await incidentsApi.create({
        title: title.trim(),
        description: description.trim() || null,
        status,
        severity: severity || null,
        cluster_label: parsedCluster,
        first_seen_at: firstIso,
        last_seen_at: lastIso,
      });
      onCreated(created);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setApiError(
        normalized.message || "Unable to create the incident. Please try again.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      isOpen={isOpen}
      onClose={() => {
        if (!submitting) onClose();
      }}
      title="Create Incident"
      description="Track a grouped customer-impacting incident in PostgreSQL. Only administrators can create incidents."
      className="max-w-xl"
      footer={
        <>
          <Button
            variant="secondary"
            size="sm"
            onClick={onClose}
            disabled={submitting}
          >
            Cancel
          </Button>
          <Button
            type="submit"
            form="create-incident-form"
            size="sm"
            isLoading={submitting}
          >
            Create Incident
          </Button>
        </>
      }
    >
      <form
        id="create-incident-form"
        onSubmit={handleSubmit}
        noValidate
        className="space-y-4"
      >
        {apiError && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{apiError}</span>
          </div>
        )}

        <Input
          label="Title *"
          name="title"
          placeholder="e.g., EU Checkout Gateway Latency Spike"
          value={title}
          onChange={(event) => {
            setTitle(event.target.value);
            if (fieldErrors.title) {
              setFieldErrors((prev) => ({ ...prev, title: undefined }));
            }
          }}
          error={fieldErrors.title}
          maxLength={255}
          autoFocus
        />

        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="create-incident-description"
            className="text-xs font-medium text-ink"
          >
            Description
          </label>
          <textarea
            id="create-incident-description"
            name="description"
            rows={3}
            placeholder="Summarize impact, affected regions, or initial root-cause findings..."
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="create-incident-status"
              className="text-xs font-medium text-ink"
            >
              Status
            </label>
            <select
              id="create-incident-status"
              name="status"
              value={status}
              onChange={(event) => setStatus(event.target.value as IncidentStatus)}
              className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
            >
              {INCIDENT_STATUS_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="create-incident-severity"
              className="text-xs font-medium text-ink"
            >
              Severity
            </label>
            <select
              id="create-incident-severity"
              name="severity"
              value={severity}
              onChange={(event) =>
                setSeverity(event.target.value as IncidentSeverity | "")
              }
              className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
            >
              <option value="">Unset</option>
              {INCIDENT_SEVERITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <Input
            label="Cluster Label"
            name="cluster_label"
            type="number"
            step="1"
            placeholder="Optional"
            value={clusterLabel}
            onChange={(event) => {
              setClusterLabel(event.target.value);
              if (fieldErrors.clusterLabel) {
                setFieldErrors((prev) => ({ ...prev, clusterLabel: undefined }));
              }
            }}
            error={fieldErrors.clusterLabel}
          />
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="First Seen (optional)"
            name="first_seen_at"
            type="datetime-local"
            value={firstSeenAt}
            onChange={(event) => {
              setFirstSeenAt(event.target.value);
              if (fieldErrors.timestamps) {
                setFieldErrors((prev) => ({ ...prev, timestamps: undefined }));
              }
            }}
          />
          <Input
            label="Last Seen (optional)"
            name="last_seen_at"
            type="datetime-local"
            value={lastSeenAt}
            onChange={(event) => {
              setLastSeenAt(event.target.value);
              if (fieldErrors.timestamps) {
                setFieldErrors((prev) => ({ ...prev, timestamps: undefined }));
              }
            }}
          />
        </div>
        {fieldErrors.timestamps && (
          <p role="alert" className="text-xs font-medium text-danger">
            {fieldErrors.timestamps}
          </p>
        )}
      </form>
    </Modal>
  );
}
