import {
  AlertCircle,
  BookOpen,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Database,
  FileText,
  Lock,
  RefreshCw,
  Search,
  Sparkles,
  Upload,
  X,
  XCircle,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { knowledgeApi } from "@/api/knowledgeApi";
import { SvgProgressBar } from "@/components/dashboard/SvgProgressBar";
import { DocumentDetailPanel } from "@/components/knowledge/DocumentDetailPanel";
import {
  DOCUMENT_SORT_OPTIONS,
  DOCUMENT_STATUS_OPTIONS,
  documentStatusBadgeVariant,
  formatBytes,
} from "@/components/knowledge/knowledgeBadges";
import { RagAssistantPanel } from "@/components/knowledge/RagAssistantPanel";
import { SemanticSearchPanel } from "@/components/knowledge/SemanticSearchPanel";
import { UploadDocumentModal } from "@/components/knowledge/UploadDocumentModal";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/EmptyState";
import { Skeleton } from "@/components/ui/Skeleton";
import { useAuth } from "@/hooks/useAuth";
import { useToast } from "@/hooks/useToast";
import type { ApiError } from "@/types/api";
import type {
  KnowledgeDocumentResponse,
  KnowledgeDocumentSort,
  KnowledgeDocumentStatus,
  KnowledgeSummaryResponse,
  KnowledgeSyncSource,
} from "@/types/knowledge";
import { formatLabel, formatRelativeTime } from "@/utils/formatters";

type ActiveTab = "documents" | "rag" | "search";

const PAGE_SIZE_OPTIONS = [10, 20, 50] as const;

export function KnowledgeBasePage() {
  const { user } = useAuth();
  const { showToast } = useToast();

  const isCustomer = user?.role === "customer";
  const isAdmin = user?.role === "admin";

  const [activeTab, setActiveTab] = useState<ActiveTab>("documents");

  // Overview state
  const [summary, setSummary] = useState<KnowledgeSummaryResponse | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(!isCustomer);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [syncingSource, setSyncingSource] = useState<KnowledgeSyncSource | null>(
    null,
  );

  // Document list state
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<KnowledgeDocumentStatus | "">("");
  const [sortBy, setSortBy] = useState<KnowledgeDocumentSort>("newest");
  const [page, setPage] = useState(0);
  const [pageSize, setPageSize] = useState<number>(20);
  const [documents, setDocuments] = useState<KnowledgeDocumentResponse[]>([]);
  const [totalCount, setTotalCount] = useState<number | null>(null);
  const [docsLoading, setDocsLoading] = useState(!isCustomer);
  const [docsError, setDocsError] = useState<string | null>(null);

  // Modal / Drawer state
  const [uploadOpen, setUploadOpen] = useState(false);
  const [selectedDocId, setSelectedDocId] = useState<number | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(0);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  const fetchSummary = useCallback(async () => {
    if (isCustomer) return;
    setSummaryLoading(true);
    setSummaryError(null);
    try {
      const data = await knowledgeApi.summary();
      setSummary(data);
    } catch (error) {
      const normalized = error as ApiError;
      setSummaryError(normalized.message || "Unable to load knowledge base overview.");
    } finally {
      setSummaryLoading(false);
    }
  }, [isCustomer]);

  const fetchDocuments = useCallback(async () => {
    if (isCustomer) return;
    setDocsLoading(true);
    setDocsError(null);
    try {
      const result = await knowledgeApi.listDocuments({
        skip: page * pageSize,
        limit: pageSize,
        status: statusFilter || undefined,
        sort: sortBy,
        q: debouncedSearch || undefined,
      });
      setDocuments(result.items);
      setTotalCount(result.total);
    } catch (error) {
      const normalized = error as ApiError;
      setDocsError(normalized.message || "Unable to load knowledge documents.");
    } finally {
      setDocsLoading(false);
    }
  }, [isCustomer, page, pageSize, statusFilter, sortBy, debouncedSearch]);

  useEffect(() => {
    if (isCustomer) return;
    void fetchSummary();
  }, [isCustomer, fetchSummary]);

  useEffect(() => {
    if (isCustomer) return;
    void fetchDocuments();
  }, [isCustomer, fetchDocuments]);

  if (isCustomer) {
    return (
      <Card className="mx-auto max-w-xl">
        <CardContent className="p-8 text-center">
          <div className="mx-auto mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-surface-subtle text-ink-muted ring-1 ring-inset ring-line">
            <Lock className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="text-base font-semibold text-ink">
            Restricted to Support Agents &amp; Administrators
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-xs leading-relaxed text-ink-muted">
            Internal knowledge documents, vector search, and grounded RAG question
            answering are restricted to authorized support staff.
          </p>
        </CardContent>
      </Card>
    );
  }

  function handleRefresh() {
    void fetchSummary();
    void fetchDocuments();
  }

  const hasActiveFilters = Boolean(debouncedSearch || statusFilter);

  function handleClearFilters() {
    setSearchInput("");
    setDebouncedSearch("");
    setStatusFilter("");
    setSortBy("newest");
    setPage(0);
  }

  function handleDocumentUploaded(doc: KnowledgeDocumentResponse) {
    if (doc.status === "completed") {
      showToast({
        variant: "success",
        title: "Document indexed",
        description: `"${doc.title}" was chunked into ${doc.chunk_count} vector chunk${doc.chunk_count === 1 ? "" : "s"}.`,
      });
    } else {
      showToast({
        variant: "warning",
        title: "Upload saved with ingestion failure",
        description:
          doc.error_message ||
          "Open the document details to inspect the error and retry ingestion.",
      });
    }
    setPage(0);
    handleRefresh();
  }

  function handleDocumentUpdated(doc: KnowledgeDocumentResponse) {
    setDocuments((prev) =>
      prev.map((item) => (item.id === doc.id ? doc : item)),
    );
    showToast({
      variant: doc.status === "completed" ? "success" : "warning",
      title:
        doc.status === "completed"
          ? "Document re-indexed"
          : "Re-indexing failed",
      description:
        doc.status === "completed"
          ? `${doc.chunk_count} chunk${doc.chunk_count === 1 ? "" : "s"} indexed in pgvector.`
          : doc.error_message || "Check document details and retry.",
    });
    handleRefresh();
  }

  function handleDocumentDeleted(documentId: number) {
    showToast({
      variant: "info",
      title: "Document deleted",
      description: `Document #${documentId} and its vector chunks were removed.`,
    });
    if (documents.length === 1 && page > 0) {
      setPage((prev) => Math.max(0, prev - 1));
    } else {
      void fetchDocuments();
    }
    void fetchSummary();
  }

  async function handleSyncSource(source: KnowledgeSyncSource) {
    setSyncingSource(source);
    try {
      const result = await knowledgeApi.syncSource(source);
      showToast({
        variant: "success",
        title: "Knowledge sync complete",
        description: `Inserted ${result.chunks_inserted} new chunk${result.chunks_inserted === 1 ? "" : "s"} (${result.chunks_skipped_duplicate} duplicates skipped).`,
      });
      void fetchSummary();
    } catch (error) {
      const normalized = error as ApiError;
      showToast({
        variant: "error",
        title: "Knowledge sync failed",
        description: normalized.message || "Unable to sync knowledge source.",
      });
    } finally {
      setSyncingSource(null);
    }
  }

  const startIndex = documents.length > 0 ? page * pageSize + 1 : 0;
  const endIndex = page * pageSize + documents.length;
  const hasPrevPage = page > 0;
  const hasNextPage =
    totalCount !== null ? endIndex < totalCount : documents.length === pageSize;
  const totalPages =
    totalCount !== null ? Math.max(1, Math.ceil(totalCount / pageSize)) : null;

  const summaryCards = [
    {
      label: "Total Documents",
      value: summary?.documents.total,
      icon: FileText,
      tone: "text-accent bg-accent-soft",
    },
    {
      label: "Completed",
      value: summary?.documents.completed,
      icon: CheckCircle2,
      tone: "text-teal-700 bg-success-soft",
    },
    {
      label: "Queued / Processing",
      value:
        summary !== null
          ? summary.documents.queued + summary.documents.processing
          : undefined,
      icon: Clock,
      tone: "text-amber-700 bg-warning-soft",
    },
    {
      label: "Failed",
      value: summary?.documents.failed,
      icon: XCircle,
      tone: "text-rose-700 bg-danger-soft",
    },
    {
      label: "Indexed Chunks",
      value: summary?.chunks.total,
      icon: Database,
      tone: "text-sky-700 bg-info-soft",
    },
  ];

  const chunkBreakdown: {
    key: keyof KnowledgeSummaryResponse["chunks"];
    label: string;
    color: string;
  }[] = [
    { key: "knowledge_document", label: "Uploaded Documents", color: "#4f46e5" },
    { key: "ticket_resolution", label: "Ticket Resolutions", color: "#0d9488" },
    { key: "incident", label: "Incidents", color: "#d97706" },
  ];

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h2 className="text-[22px] font-semibold tracking-[-0.025em] text-ink">
              Knowledge Base &amp; RAG
            </h2>
            {summary && (
              <Badge variant={summary.llm_configured ? "success" : "warning"} dot>
                {summary.llm_configured ? "LLM Configured" : "LLM Not Configured"}
              </Badge>
            )}
          </div>
          <p className="mt-1 text-sm text-ink-muted">
            Manage UTF-8 Markdown and text documents, inspect pgvector chunks, and
            run grounded RAG queries.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={handleRefresh}
            disabled={docsLoading || summaryLoading}
            leftIcon={
              <RefreshCw
                className={
                  docsLoading || summaryLoading
                    ? "h-3.5 w-3.5 animate-spin"
                    : "h-3.5 w-3.5"
                }
              />
            }
          >
            Refresh
          </Button>
          {isAdmin && (
            <Button
              size="sm"
              onClick={() => setUploadOpen(true)}
              leftIcon={<Upload className="h-3.5 w-3.5" />}
            >
              Upload Document
            </Button>
          )}
        </div>
      </div>

      {/* Overview Section */}
      <section aria-label="Knowledge base overview" className="space-y-4">
        {summaryError ? (
          <div
            role="alert"
            className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-rose-200 bg-danger-soft px-4 py-3 text-xs text-rose-800"
          >
            <div className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{summaryError}</span>
            </div>
            <Button variant="secondary" size="sm" onClick={() => void fetchSummary()}>
              Retry
            </Button>
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 xl:grid-cols-5">
              {summaryCards.map((card) => {
                const Icon = card.icon;
                return (
                  <Card key={card.label} className="overflow-hidden">
                    <CardContent className="p-4">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-medium text-ink-muted">
                          {card.label}
                        </p>
                        <div
                          className={`flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${card.tone}`}
                        >
                          <Icon className="h-3.5 w-3.5" aria-hidden="true" />
                        </div>
                      </div>
                      {summaryLoading && card.value === undefined ? (
                        <Skeleton className="mt-2.5 h-7 w-12" />
                      ) : (
                        <p className="mt-2 text-2xl font-semibold tracking-[-0.025em] text-ink tabular-nums">
                          {card.value ?? 0}
                        </p>
                      )}
                    </CardContent>
                  </Card>
                );
              })}
            </div>

            <Card>
              <CardHeader
                title="Vector Store Breakdown"
                description={
                  summary
                    ? `Model: ${summary.embedding_model} · ${summary.embedding_dim}-d pgvector cosine HNSW`
                    : "Distribution of indexed pgvector chunks by source type."
                }
                action={
                  isAdmin ? (
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        variant="secondary"
                        size="sm"
                        isLoading={syncingSource === "ticket_resolution"}
                        disabled={syncingSource !== null}
                        onClick={() => void handleSyncSource("ticket_resolution")}
                      >
                        Sync Resolutions
                      </Button>
                      <Button
                        variant="secondary"
                        size="sm"
                        isLoading={syncingSource === "incident"}
                        disabled={syncingSource !== null}
                        onClick={() => void handleSyncSource("incident")}
                      >
                        Sync Incidents
                      </Button>
                    </div>
                  ) : undefined
                }
              />
              <CardContent className="pt-0">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  {chunkBreakdown.map((item) => {
                    const count = summary?.chunks[item.key] ?? 0;
                    const pct =
                      summary && summary.chunks.total > 0
                        ? (count / summary.chunks.total) * 100
                        : 0;
                    return (
                      <div key={item.key} className="space-y-1.5">
                        <div className="flex items-center justify-between text-xs">
                          <span className="font-medium text-ink-secondary">
                            {item.label}
                          </span>
                          <span className="font-mono text-[11px] font-semibold text-ink tabular-nums">
                            {count}
                          </span>
                        </div>
                        <SvgProgressBar
                          percentage={pct}
                          color={item.color}
                          label={`${item.label} (${count} chunks)`}
                        />
                      </div>
                    );
                  })}
                </div>
              </CardContent>
            </Card>
          </>
        )}
      </section>

      {/* Workspace Tabs */}
      <div
        role="tablist"
        aria-label="Knowledge base views"
        className="flex flex-wrap gap-1 rounded-xl border border-line bg-surface p-1 shadow-xs"
      >
        {(
          [
            { id: "documents", label: "Documents", icon: BookOpen },
            { id: "rag", label: "Ask AI (RAG)", icon: Sparkles },
            { id: "search", label: "Semantic Search", icon: Search },
          ] as const
        ).map((tab) => {
          const Icon = tab.icon;
          const active = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setActiveTab(tab.id)}
              className={
                active
                  ? "inline-flex cursor-pointer items-center gap-2 rounded-lg bg-accent px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors"
                  : "inline-flex cursor-pointer items-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium text-ink-secondary transition-colors hover:bg-surface-subtle hover:text-ink"
              }
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {/* Tab Content */}
      {activeTab === "documents" && (
        <Card className="overflow-hidden">
          <div className="border-b border-line bg-canvas/50 p-4">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-12">
              <div className="relative md:col-span-5">
                <Search
                  className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-ink-subtle"
                  aria-hidden="true"
                />
                <input
                  type="search"
                  aria-label="Search documents"
                  placeholder="Search title or filename..."
                  value={searchInput}
                  onChange={(event) => setSearchInput(event.target.value)}
                  className="h-9.5 w-full rounded-lg border border-line bg-surface pr-3.5 pl-9 text-sm text-ink placeholder:text-ink-subtle transition-colors hover:border-line-strong focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                />
              </div>

              <div className="md:col-span-3">
                <select
                  aria-label="Filter by status"
                  value={statusFilter}
                  onChange={(event) => {
                    setStatusFilter(
                      event.target.value as KnowledgeDocumentStatus | "",
                    );
                    setPage(0);
                  }}
                  className="h-9.5 w-full rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                >
                  <option value="">All statuses</option>
                  {DOCUMENT_STATUS_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              </div>

              <div className="flex gap-2 md:col-span-4">
                <select
                  aria-label="Sort documents"
                  value={sortBy}
                  onChange={(event) => {
                    setSortBy(event.target.value as KnowledgeDocumentSort);
                    setPage(0);
                  }}
                  className="h-9.5 w-full min-w-0 rounded-lg border border-line bg-surface px-3 text-sm text-ink focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
                >
                  {DOCUMENT_SORT_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>

                {hasActiveFilters && (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={handleClearFilters}
                    aria-label="Clear filters"
                    className="h-9.5 shrink-0 px-2.5 text-ink-muted hover:text-ink"
                  >
                    <X className="h-4 w-4" />
                  </Button>
                )}
              </div>
            </div>
          </div>

          {docsError ? (
            <div className="p-8 text-center" role="alert">
              <AlertCircle className="mx-auto h-5 w-5 text-danger" aria-hidden="true" />
              <h3 className="mt-2 text-sm font-semibold text-ink">
                Failed to load documents
              </h3>
              <p className="mt-1 text-xs text-ink-muted">{docsError}</p>
              <Button
                variant="secondary"
                size="sm"
                className="mt-3"
                onClick={() => void fetchDocuments()}
              >
                Try again
              </Button>
            </div>
          ) : docsLoading ? (
            <div className="divide-y divide-line p-4" aria-label="Loading documents">
              {Array.from({ length: 4 }).map((_, index) => (
                <div key={index} className="flex items-center justify-between py-3.5">
                  <div className="space-y-1.5">
                    <Skeleton className="h-4 w-56" />
                    <Skeleton className="h-3 w-36" />
                  </div>
                  <Skeleton className="h-5 w-20 rounded-full" />
                </div>
              ))}
            </div>
          ) : documents.length === 0 ? (
            <div className="p-8">
              <EmptyState
                icon={<BookOpen className="h-5 w-5" aria-hidden="true" />}
                title={
                  hasActiveFilters
                    ? "No documents match your filters"
                    : "No knowledge documents uploaded yet"
                }
                description={
                  hasActiveFilters
                    ? "Try clearing your search term or status filter."
                    : isAdmin
                      ? "Upload a .txt or .md document to chunk, embed, and index it for semantic search and RAG."
                      : "Uploaded documentation will appear here once added by an administrator."
                }
                action={
                  hasActiveFilters ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={handleClearFilters}
                    >
                      Clear filters
                    </Button>
                  ) : isAdmin ? (
                    <Button
                      size="sm"
                      onClick={() => setUploadOpen(true)}
                      leftIcon={<Upload className="h-3.5 w-3.5" />}
                    >
                      Upload Document
                    </Button>
                  ) : undefined
                }
              />
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[740px] border-collapse text-left">
                <thead>
                  <tr className="border-b border-line bg-canvas/70 text-[11px] font-semibold tracking-[0.05em] text-ink-muted uppercase">
                    <th scope="col" className="px-5 py-3">
                      Document
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Type
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Status
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Chunks
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Size
                    </th>
                    <th scope="col" className="px-4 py-3">
                      Updated
                    </th>
                    <th scope="col" className="px-5 py-3 text-right">
                      Action
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {documents.map((doc) => (
                    <tr
                      key={doc.id}
                      onClick={() => setSelectedDocId(doc.id)}
                      className="group cursor-pointer transition-colors hover:bg-canvas/70"
                    >
                      <td className="max-w-md px-5 py-3.5">
                        <p className="truncate text-[13.5px] font-medium text-ink transition-colors group-hover:text-accent">
                          {doc.title}
                        </p>
                        <p className="mt-0.5 truncate font-mono text-[11px] text-ink-muted">
                          {doc.filename}
                        </p>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <Badge variant="neutral">{doc.content_type}</Badge>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap">
                        <Badge variant={documentStatusBadgeVariant(doc.status)} dot>
                          {formatLabel(doc.status)}
                        </Badge>
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap font-mono text-xs text-ink-secondary tabular-nums">
                        {doc.chunk_count}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap text-xs text-ink-muted tabular-nums">
                        {formatBytes(doc.file_size_bytes)}
                      </td>
                      <td className="px-4 py-3.5 whitespace-nowrap text-xs text-ink-muted tabular-nums">
                        {formatRelativeTime(doc.updated_at)}
                      </td>
                      <td className="px-5 py-3.5 text-right whitespace-nowrap">
                        <button
                          type="button"
                          onClick={(event) => {
                            event.stopPropagation();
                            setSelectedDocId(doc.id);
                          }}
                          className="cursor-pointer rounded-md px-2.5 py-1 text-xs font-medium text-accent transition-colors hover:bg-accent-soft"
                        >
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {!docsError && (documents.length > 0 || page > 0) && (
            <div className="flex flex-col items-center justify-between gap-3 border-t border-line bg-canvas/40 px-5 py-3 sm:flex-row">
              <div className="flex items-center gap-3 text-xs text-ink-muted">
                <span className="tabular-nums">
                  {documents.length > 0
                    ? totalCount !== null
                      ? `Showing ${startIndex}–${endIndex} of ${totalCount}`
                      : `Showing ${startIndex}–${endIndex}`
                    : "No rows on this page"}
                </span>
                <span className="text-line-strong" aria-hidden="true">
                  |
                </span>
                <label className="inline-flex items-center gap-1.5">
                  <span>Rows</span>
                  <select
                    aria-label="Rows per page"
                    value={pageSize}
                    onChange={(event) => {
                      setPageSize(Number(event.target.value));
                      setPage(0);
                    }}
                    className="h-7 rounded-md border border-line bg-surface px-2 text-xs text-ink focus:border-accent focus:outline-none"
                  >
                    {PAGE_SIZE_OPTIONS.map((size) => (
                      <option key={size} value={size}>
                        {size}
                      </option>
                    ))}
                  </select>
                </label>
              </div>

              <div className="flex items-center gap-2">
                {totalPages !== null && (
                  <span className="mr-1 text-xs text-ink-muted tabular-nums">
                    Page {page + 1} of {totalPages}
                  </span>
                )}
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setPage((prev) => Math.max(0, prev - 1))}
                  disabled={!hasPrevPage || docsLoading}
                  leftIcon={<ChevronLeft className="h-3.5 w-3.5" />}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setPage((prev) => prev + 1)}
                  disabled={!hasNextPage || docsLoading}
                  rightIcon={<ChevronRight className="h-3.5 w-3.5" />}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
        </Card>
      )}

      {activeTab === "rag" && (
        <RagAssistantPanel llmConfigured={summary?.llm_configured ?? null} />
      )}

      {activeTab === "search" && <SemanticSearchPanel />}

      {/* Modals / Drawers */}
      {isAdmin && (
        <UploadDocumentModal
          isOpen={uploadOpen}
          onClose={() => setUploadOpen(false)}
          onUploaded={handleDocumentUploaded}
        />
      )}

      <DocumentDetailPanel
        documentId={selectedDocId}
        currentUser={user}
        onClose={() => setSelectedDocId(null)}
        onUpdated={handleDocumentUpdated}
        onDeleted={handleDocumentDeleted}
      />
    </div>
  );
}
