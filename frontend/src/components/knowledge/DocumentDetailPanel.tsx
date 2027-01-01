import {
  AlertCircle,
  Calendar,
  FileText,
  HardDrive,
  Hash,
  Layers,
  RefreshCw,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { knowledgeApi } from "@/api/knowledgeApi";
import {
  documentStatusBadgeVariant,
  formatBytes,
} from "@/components/knowledge/knowledgeBadges";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Skeleton } from "@/components/ui/Skeleton";
import type { ApiError } from "@/types/api";
import type { UserResponse } from "@/types/auth";
import type {
  KnowledgeDocumentDetailResponse,
  KnowledgeDocumentResponse,
} from "@/types/knowledge";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

interface DocumentDetailPanelProps {
  documentId: number | null;
  currentUser: UserResponse | null;
  onClose: () => void;
  onUpdated: (document: KnowledgeDocumentResponse) => void;
  onDeleted: (documentId: number) => void;
}

export function DocumentDetailPanel({
  documentId,
  currentUser,
  onClose,
  onUpdated,
  onDeleted,
}: DocumentDetailPanelProps) {
  const [detail, setDetail] = useState<KnowledgeDocumentDetailResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [retrying, setRetrying] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const isAdmin = currentUser?.role === "admin";

  const fetchDetail = useCallback(async () => {
    if (documentId === null) return;
    setLoading(true);
    setLoadError(null);
    setActionError(null);
    setConfirmDelete(false);
    try {
      const record = await knowledgeApi.getDocument(documentId);
      setDetail(record);
    } catch (error) {
      const normalized = error as ApiError;
      setLoadError(normalized.message || "Unable to load document details.");
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    if (documentId === null) {
      setDetail(null);
      return;
    }
    void fetchDetail();
  }, [documentId, fetchDetail]);

  useEffect(() => {
    if (documentId === null) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !retrying && !deleting) {
        onClose();
      }
    }
    document.addEventListener("keydown", handleKeyDown);
    document.body.style.overflow = "hidden";
    return () => {
      document.removeEventListener("keydown", handleKeyDown);
      document.body.style.overflow = "";
    };
  }, [documentId, retrying, deleting, onClose]);

  if (documentId === null) return null;

  async function handleRetry() {
    if (!detail || !isAdmin) return;
    setActionError(null);
    setRetrying(true);
    try {
      const updated = await knowledgeApi.retryIngestion(detail.id);
      onUpdated(updated);
      await fetchDetail();
    } catch (error) {
      const normalized = error as ApiError;
      setActionError(
        normalized.message || "Unable to retry document ingestion.",
      );
    } finally {
      setRetrying(false);
    }
  }

  async function handleDelete() {
    if (!detail || !isAdmin) return;
    setActionError(null);
    setDeleting(true);
    try {
      await knowledgeApi.deleteDocument(detail.id);
      onDeleted(detail.id);
      onClose();
    } catch (error) {
      const normalized = error as ApiError;
      setActionError(
        normalized.message || "Unable to delete this document.",
      );
      setConfirmDelete(false);
    } finally {
      setDeleting(false);
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-labelledby="kb-detail-title"
    >
      <div
        className="fixed inset-0 bg-slate-950/45 backdrop-blur-[2px]"
        onClick={() => {
          if (!retrying && !deleting) onClose();
        }}
        aria-hidden="true"
      />

      <div className="animate-fade-in-up relative z-10 flex h-full w-full max-w-2xl flex-col border-l border-line bg-surface shadow-[var(--shadow-elevated)]">
        {/* Header */}
        <div className="flex items-start justify-between gap-4 border-b border-line px-6 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-md bg-surface-subtle px-2 py-0.5 font-mono text-[11px] font-medium text-ink-secondary">
                <Hash className="h-3 w-3" aria-hidden="true" />
                {documentId}
              </span>
              {detail && (
                <>
                  <Badge variant={documentStatusBadgeVariant(detail.status)} dot>
                    {formatLabel(detail.status)}
                  </Badge>
                  <Badge variant="neutral">{detail.content_type}</Badge>
                </>
              )}
            </div>
            <h2
              id="kb-detail-title"
              className="mt-2.5 text-base font-semibold tracking-[-0.015em] text-ink"
            >
              {detail ? detail.title : "Document Details"}
            </h2>
          </div>

          <button
            type="button"
            onClick={() => {
              if (!retrying && !deleting) onClose();
            }}
            aria-label="Close document details"
            className="cursor-pointer rounded-md p-1.5 text-ink-muted transition-colors hover:bg-surface-subtle hover:text-ink"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {loading ? (
            <div className="space-y-4" aria-label="Loading document details">
              <Skeleton className="h-24 w-full rounded-lg" />
              <Skeleton className="h-36 w-full rounded-lg" />
            </div>
          ) : loadError ? (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-danger-soft p-5 text-center"
            >
              <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
              <p className="mt-2 text-sm font-semibold text-rose-900">
                Failed to load document
              </p>
              <p className="mt-1 text-xs text-rose-800">{loadError}</p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => void fetchDetail()}
              >
                Try again
              </Button>
            </div>
          ) : detail ? (
            <>
              {actionError && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-2.5 text-xs text-rose-800"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                  <span>{actionError}</span>
                </div>
              )}

              {detail.status === "failed" && detail.error_message && (
                <div
                  role="alert"
                  className="flex items-start gap-2.5 rounded-lg border border-rose-200 bg-danger-soft px-3.5 py-3 text-xs text-rose-900"
                >
                  <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-danger" aria-hidden="true" />
                  <div>
                    <p className="font-semibold">Ingestion failed</p>
                    <p className="mt-0.5 text-rose-800">{detail.error_message}</p>
                  </div>
                </div>
              )}

              {/* Metadata */}
              <dl className="grid grid-cols-1 gap-3 rounded-lg border border-line bg-surface p-3.5 sm:grid-cols-2">
                <div className="flex items-center gap-2.5">
                  <FileText className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-[11px] text-ink-muted">Filename</dt>
                    <dd className="truncate font-mono text-xs font-medium text-ink">
                      {detail.filename}
                    </dd>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <HardDrive className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-[11px] text-ink-muted">Size</dt>
                    <dd className="text-xs font-medium text-ink">
                      {formatBytes(detail.file_size_bytes)}
                    </dd>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <Layers className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-[11px] text-ink-muted">Indexed Chunks</dt>
                    <dd className="text-xs font-medium text-ink">
                      {detail.chunk_count} chunk{detail.chunk_count === 1 ? "" : "s"}
                    </dd>
                  </div>
                </div>
                <div className="flex items-center gap-2.5">
                  <Calendar className="h-4 w-4 shrink-0 text-ink-subtle" aria-hidden="true" />
                  <div className="min-w-0">
                    <dt className="text-[11px] text-ink-muted">Last Updated</dt>
                    <dd className="text-xs font-medium text-ink">
                      {formatRelativeTime(detail.updated_at)}
                    </dd>
                  </div>
                </div>
              </dl>

              {/* Indexed Chunks */}
              <section>
                <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                  Indexed Vector Chunks ({detail.chunks.length})
                </h3>
                {detail.chunks.length === 0 ? (
                  <p className="mt-2 rounded-lg border border-dashed border-line bg-canvas/50 px-4 py-4 text-xs text-ink-muted">
                    No vector chunks are currently stored for this document.
                  </p>
                ) : (
                  <div className="mt-2 space-y-2">
                    {detail.chunks.map((chunk) => (
                      <div
                        key={chunk.id}
                        className="rounded-lg border border-line bg-canvas/60 p-3"
                      >
                        <div className="mb-1.5 flex items-center justify-between text-[11px] text-ink-muted">
                          <span className="font-mono font-medium text-ink-secondary">
                            Chunk #{chunk.chunk_index}
                          </span>
                          <span>{chunk.content.length} chars</span>
                        </div>
                        <p className="text-xs leading-relaxed text-ink-secondary">
                          {chunk.content}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </section>

              {/* Raw Document Text */}
              <section>
                <h3 className="text-[11px] font-semibold tracking-[0.06em] text-ink-muted uppercase">
                  Source Content
                </h3>
                <pre className="mt-2 max-h-64 overflow-y-auto rounded-lg border border-line bg-canvas/70 p-4 font-mono text-xs leading-relaxed whitespace-pre-wrap text-ink-secondary">
                  {detail.content}
                </pre>
              </section>
            </>
          ) : null}
        </div>

        {/* Footer */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line bg-canvas/70 px-6 py-3.5">
          <div>
            {isAdmin &&
              detail &&
              (confirmDelete ? (
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-medium text-danger">
                    Delete doc &amp; {detail.chunk_count} chunk
                    {detail.chunk_count === 1 ? "" : "s"}?
                  </span>
                  <Button
                    variant="danger"
                    size="sm"
                    onClick={() => void handleDelete()}
                    isLoading={deleting}
                  >
                    Confirm Delete
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => setConfirmDelete(false)}
                    disabled={deleting}
                  >
                    Cancel
                  </Button>
                </div>
              ) : (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setConfirmDelete(true)}
                  disabled={retrying}
                  leftIcon={<Trash2 className="h-3.5 w-3.5 text-danger" />}
                  className="text-danger hover:bg-danger-soft hover:text-danger"
                >
                  Delete Document
                </Button>
              ))}
          </div>

          <div className="flex items-center gap-2">
            {isAdmin && detail && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => void handleRetry()}
                isLoading={retrying}
                disabled={deleting}
                leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
              >
                {detail.status === "failed" ? "Retry Ingestion" : "Re-index"}
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              onClick={onClose}
              disabled={retrying || deleting}
            >
              Close
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
