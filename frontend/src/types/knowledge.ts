export type KnowledgeDocumentStatus =
  | "queued"
  | "processing"
  | "completed"
  | "failed";

export type KnowledgeDocumentContentType = "text/plain" | "text/markdown";

export type KnowledgeDocumentSort = "newest" | "oldest" | "title" | "size";

export type KnowledgeSourceType =
  | "ticket_resolution"
  | "incident"
  | "knowledge_document";

export type KnowledgeSyncSource = "ticket_resolution" | "incident";

export interface KnowledgeDocumentResponse {
  id: number;
  title: string;
  filename: string;
  content_type: KnowledgeDocumentContentType;
  file_size_bytes: number;
  status: KnowledgeDocumentStatus;
  error_message: string | null;
  chunk_count: number;
  uploaded_by_id: number | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeChunkPreview {
  id: number;
  chunk_index: number;
  content: string;
  created_at: string;
}

export interface KnowledgeDocumentDetailResponse
  extends KnowledgeDocumentResponse {
  content: string;
  chunks: KnowledgeChunkPreview[];
}

export interface KnowledgeDocumentCreateRequest {
  title: string;
  filename: string;
  content_type: KnowledgeDocumentContentType;
  content: string;
}

export interface KnowledgeSummaryResponse {
  documents: {
    total: number;
    queued: number;
    processing: number;
    completed: number;
    failed: number;
  };
  chunks: {
    total: number;
    knowledge_document: number;
    ticket_resolution: number;
    incident: number;
  };
  embedding_model: string;
  embedding_dim: number;
  llm_configured: boolean;
  max_file_size_bytes: number;
  supported_extensions: string[];
}

export interface KnowledgeSearchRequest {
  query: string;
  top_k?: number;
  similarity_threshold?: number;
  source_types?: KnowledgeSourceType[];
}

export interface KnowledgeSearchResultItem {
  id: number;
  source_type: string;
  source_id: number | null;
  chunk_index: number;
  similarity_score: number;
  content: string;
  metadata: Record<string, unknown>;
}

export interface KnowledgeSearchResponse {
  query: string;
  result_count: number;
  results: KnowledgeSearchResultItem[];
}

export interface KnowledgeSyncResponse {
  source_type: KnowledgeSyncSource;
  records_scanned: number;
  chunks_prepared: number;
  chunks_inserted: number;
  chunks_skipped_duplicate: number;
  records_skipped_empty: number;
}

export interface RAGQueryRequest {
  query: string;
  top_k?: number;
  similarity_threshold?: number;
}

export interface RAGSourceResponse {
  source_type: string;
  source_id: number | null;
  similarity_score: number;
  excerpt: string;
}

export interface RAGAnswerResponse {
  query: string;
  answer: string;
  sources: RAGSourceResponse[];
  model_name: string | null;
  retrieval_count: number;
  insufficient_context: boolean;
}
