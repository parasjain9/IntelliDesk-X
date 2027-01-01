import { AlertCircle, FileText, Upload } from "lucide-react";
import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from "react";

import { knowledgeApi } from "@/api/knowledgeApi";
import { formatBytes } from "@/components/knowledge/knowledgeBadges";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Modal } from "@/components/ui/Modal";
import type { ApiError } from "@/types/api";
import type {
  KnowledgeDocumentContentType,
  KnowledgeDocumentResponse,
} from "@/types/knowledge";

const MAX_BYTES = 1_048_576; // 1 MiB
const ALLOWED_EXTENSIONS = [".txt", ".md"];

interface UploadDocumentModalProps {
  isOpen: boolean;
  onClose: () => void;
  onUploaded: (document: KnowledgeDocumentResponse) => void;
}

function detectExtension(filename: string): string {
  const idx = filename.lastIndexOf(".");
  if (idx === -1) return "";
  return filename.slice(idx).toLowerCase();
}

function inferContentType(filename: string): KnowledgeDocumentContentType {
  return detectExtension(filename) === ".md" ? "text/markdown" : "text/plain";
}

export function UploadDocumentModal({
  isOpen,
  onClose,
  onUploaded,
}: UploadDocumentModalProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const [title, setTitle] = useState("");
  const [filename, setFilename] = useState("");
  const [contentType, setContentType] =
    useState<KnowledgeDocumentContentType>("text/markdown");
  const [content, setContent] = useState("");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setTitle("");
      setFilename("");
      setContentType("text/markdown");
      setContent("");
      setErrorMessage(null);
      setSubmitting(false);
    }
  }, [isOpen]);

  async function handleFileSelected(event: ChangeEvent<HTMLInputElement>) {
    setErrorMessage(null);
    const file = event.target.files?.[0];
    if (!file) return;

    const ext = detectExtension(file.name);
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setErrorMessage(
        `Unsupported file type '${ext || "unknown"}'. Only UTF-8 .txt and .md files are supported.`,
      );
      event.target.value = "";
      return;
    }

    if (file.size > MAX_BYTES) {
      setErrorMessage(
        `File exceeds maximum allowed size (${formatBytes(MAX_BYTES)}).`,
      );
      event.target.value = "";
      return;
    }

    try {
      const text = await file.text();
      if (!text.trim()) {
        setErrorMessage("Selected file is empty.");
        return;
      }
      setFilename(file.name);
      setContentType(inferContentType(file.name));
      setContent(text);
      if (!title.trim()) {
        setTitle(file.name.replace(/\.(md|txt)$/i, "").replace(/[-_]+/g, " ").trim());
      }
    } catch {
      setErrorMessage("Unable to read the selected file as UTF-8 text.");
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);

    const trimmedTitle = title.trim();
    const trimmedFilename = filename.trim();
    const trimmedContent = content.trim();

    if (!trimmedTitle) {
      setErrorMessage("Title is required.");
      return;
    }
    if (!trimmedFilename) {
      setErrorMessage("Filename is required (e.g., runbook.md or faq.txt).");
      return;
    }
    const ext = detectExtension(trimmedFilename);
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      setErrorMessage("Filename must end with .txt or .md.");
      return;
    }
    if (!trimmedContent) {
      setErrorMessage("Document content cannot be empty.");
      return;
    }

    const byteLength = new TextEncoder().encode(trimmedContent).byteLength;
    if (byteLength > MAX_BYTES) {
      setErrorMessage(
        `Document exceeds maximum allowed size (${formatBytes(MAX_BYTES)}).`,
      );
      return;
    }

    const effectiveContentType: KnowledgeDocumentContentType =
      ext === ".md" ? "text/markdown" : "text/plain";

    setSubmitting(true);
    try {
      const doc = await knowledgeApi.uploadDocument({
        title: trimmedTitle,
        filename: trimmedFilename,
        content_type: effectiveContentType,
        content: trimmedContent,
      });
      onUploaded(doc);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setErrorMessage(
        normalized.message || "Unable to upload document. Please try again.",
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
      title="Upload Knowledge Document"
      description="Upload a UTF-8 .txt or .md file (max 1 MB). Content is chunked, embedded (384-d), and indexed in pgvector."
      className="max-w-2xl"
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
            form="upload-knowledge-doc-form"
            size="sm"
            isLoading={submitting}
            leftIcon={<Upload className="h-3.5 w-3.5" />}
          >
            Upload &amp; Index
          </Button>
        </>
      }
    >
      <form
        id="upload-knowledge-doc-form"
        onSubmit={handleSubmit}
        noValidate
        className="space-y-4"
      >
        {errorMessage && (
          <div
            role="alert"
            className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}

        {/* File picker */}
        <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-line-strong bg-canvas/60 px-4 py-5 text-center">
          <FileText className="h-6 w-6 text-ink-subtle" aria-hidden="true" />
          <p className="mt-2 text-xs font-medium text-ink">
            Select a local Markdown (.md) or Plain Text (.txt) file
          </p>
          <p className="mt-0.5 text-[11px] text-ink-muted">
            Max {formatBytes(MAX_BYTES)} · PDF/DOCX parsing requires additional backend dependencies
          </p>
          <input
            ref={fileInputRef}
            type="file"
            accept=".txt,.md,text/plain,text/markdown"
            onChange={(event) => void handleFileSelected(event)}
            aria-label="Choose knowledge document file"
            className="sr-only"
          />
          <Button
            variant="secondary"
            size="sm"
            className="mt-3"
            onClick={() => fileInputRef.current?.click()}
            disabled={submitting}
          >
            Choose File
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <Input
            label="Title *"
            name="doc-title"
            placeholder="e.g., Billing Refund Runbook"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={255}
          />
          <Input
            label="Filename *"
            name="doc-filename"
            placeholder="e.g., billing-refund.md"
            value={filename}
            onChange={(event) => {
              const val = event.target.value;
              setFilename(val);
              setContentType(inferContentType(val));
            }}
            maxLength={255}
          />
        </div>

        <div className="flex flex-col gap-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="kb-doc-content"
              className="text-xs font-medium text-ink"
            >
              Document Content *
            </label>
            <span className="font-mono text-[10.5px] text-ink-muted">
              {contentType} · {formatBytes(new TextEncoder().encode(content).byteLength)}
            </span>
          </div>
          <textarea
            id="kb-doc-content"
            name="content"
            rows={7}
            placeholder="Paste UTF-8 text or Markdown content, or load a file above..."
            value={content}
            onChange={(event) => setContent(event.target.value)}
            className="w-full resize-y rounded-lg border border-line bg-surface px-3.5 py-2.5 font-mono text-xs leading-relaxed text-ink placeholder:font-sans placeholder:text-ink-subtle transition-colors duration-150 hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
          />
        </div>
      </form>
    </Modal>
  );
}
