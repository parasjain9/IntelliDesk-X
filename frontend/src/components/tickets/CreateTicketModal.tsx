import { AlertCircle } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";

import { ticketsApi } from "@/api/ticketsApi";
import {
  COMMON_QUEUE_SUGGESTIONS,
  TICKET_PRIORITY_OPTIONS,
} from "@/components/tickets/ticketBadges";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import type { ApiError } from "@/types/api";
import type { TicketPriority, TicketResponse } from "@/types/ticket";

interface CreateTicketModalProps {
  isOpen: boolean;
  onClose: () => void;
  onCreated: (ticket: TicketResponse) => void;
}

interface FieldErrors {
  subject?: string;
  description?: string;
  queue?: string;
  language?: string;
}

export function CreateTicketModal({
  isOpen,
  onClose,
  onCreated,
}: CreateTicketModalProps) {
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TicketPriority | "">("");
  const [queue, setQueue] = useState("");
  const [language, setLanguage] = useState("en");
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [apiError, setApiError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setSubject("");
      setDescription("");
      setPriority("");
      setQueue("");
      setLanguage("en");
      setFieldErrors({});
      setApiError(null);
      setSubmitting(false);
    }
  }, [isOpen]);

  function validate(): FieldErrors {
    const errors: FieldErrors = {};
    const trimmedSubject = subject.trim();
    const trimmedDescription = description.trim();
    const trimmedQueue = queue.trim();
    const trimmedLanguage = language.trim();

    if (!trimmedSubject) {
      errors.subject = "Subject is required.";
    } else if (trimmedSubject.length > 255) {
      errors.subject = "Subject must be 255 characters or fewer.";
    }

    if (!trimmedDescription) {
      errors.description = "Description is required.";
    }

    if (trimmedQueue.length > 100) {
      errors.queue = "Queue must be 100 characters or fewer.";
    }

    if (trimmedLanguage.length > 20) {
      errors.language = "Language code must be 20 characters or fewer.";
    }

    return errors;
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setApiError(null);

    const errors = validate();
    setFieldErrors(errors);
    if (Object.keys(errors).length > 0) return;

    setSubmitting(true);
    try {
      const created = await ticketsApi.create({
        subject: subject.trim(),
        description: description.trim(),
        priority: priority || null,
        queue: queue.trim() || null,
        language: language.trim() || null,
      });
      onCreated(created);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setApiError(
        normalized.message || "Unable to create the ticket. Please try again.",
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
      title="Create Support Ticket"
      description="Submit a new ticket to the PostgreSQL support queue. New tickets start in Open status."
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
            form="create-ticket-form"
            size="sm"
            isLoading={submitting}
          >
            Create Ticket
          </Button>
        </>
      }
    >
      <form
        id="create-ticket-form"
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
          label="Subject *"
          name="subject"
          placeholder="e.g., Invoice PDF export returns 500 error"
          value={subject}
          onChange={(event) => {
            setSubject(event.target.value);
            if (fieldErrors.subject) {
              setFieldErrors((prev) => ({ ...prev, subject: undefined }));
            }
          }}
          error={fieldErrors.subject}
          maxLength={255}
          autoFocus
        />

        <div className="flex flex-col gap-1.5">
          <label
            htmlFor="create-ticket-description"
            className="text-xs font-medium text-ink"
          >
            Description *
          </label>
          <textarea
            id="create-ticket-description"
            name="description"
            rows={4}
            placeholder="Describe the issue, affected workflow, and any relevant error messages..."
            value={description}
            onChange={(event) => {
              setDescription(event.target.value);
              if (fieldErrors.description) {
                setFieldErrors((prev) => ({ ...prev, description: undefined }));
              }
            }}
            aria-invalid={Boolean(fieldErrors.description)}
            className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 text-sm text-ink placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15 aria-[invalid=true]:border-danger aria-[invalid=true]:focus:ring-danger/15"
          />
          {fieldErrors.description && (
            <p role="alert" className="text-xs font-medium text-danger">
              {fieldErrors.description}
            </p>
          )}
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <div className="flex flex-col gap-1.5">
            <label
              htmlFor="create-ticket-priority"
              className="text-xs font-medium text-ink"
            >
              Priority
            </label>
            <select
              id="create-ticket-priority"
              name="priority"
              value={priority}
              onChange={(event) =>
                setPriority(event.target.value as TicketPriority | "")
              }
              className="h-10 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
            >
              <option value="">Unset</option>
              {TICKET_PRIORITY_OPTIONS.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-2">
            <Input
              label="Queue"
              name="queue"
              list="ticket-queue-suggestions"
              placeholder="e.g., Technical Support"
              value={queue}
              onChange={(event) => {
                setQueue(event.target.value);
                if (fieldErrors.queue) {
                  setFieldErrors((prev) => ({ ...prev, queue: undefined }));
                }
              }}
              error={fieldErrors.queue}
              maxLength={100}
            />
            <datalist id="ticket-queue-suggestions">
              {COMMON_QUEUE_SUGGESTIONS.map((item) => (
                <option key={item} value={item} />
              ))}
            </datalist>
          </div>
        </div>

        <div className="max-w-[180px]">
          <Input
            label="Language"
            name="language"
            placeholder="en, de, es..."
            value={language}
            onChange={(event) => {
              setLanguage(event.target.value);
              if (fieldErrors.language) {
                setFieldErrors((prev) => ({ ...prev, language: undefined }));
              }
            }}
            error={fieldErrors.language}
            hint="Optional ISO code"
            maxLength={20}
          />
        </div>
      </form>
    </Modal>
  );
}
