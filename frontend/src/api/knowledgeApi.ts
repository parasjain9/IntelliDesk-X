import { apiClient } from "@/api/client";
import type {
  KnowledgeDocumentCreateRequest,
  KnowledgeDocumentDetailResponse,
  KnowledgeDocumentResponse,
  KnowledgeDocumentSort,
  KnowledgeDocumentStatus,
  KnowledgeSearchRequest,
  KnowledgeSearchResponse,
  KnowledgeSummaryResponse,
  KnowledgeSyncResponse,
  KnowledgeSyncSource,
  RAGAnswerResponse,
  RAGQueryRequest,
} from "@/types/knowledge";

export interface ListKnowledgeDocumentsParams {
  skip?: number;
  limit?: number;
  status?: KnowledgeDocumentStatus;
  sort?: KnowledgeDocumentSort;
  q?: string;
}

export interface KnowledgeDocumentListResult {
  items: KnowledgeDocumentResponse[];
  total: number | null;
}

function parseTotalCountHeader(headers: unknown): number | null {
  if (!headers || typeof headers !== "object") return null;
  const record = headers as Record<string, unknown>;
  const raw = record["x-total-count"] ?? record["X-Total-Count"];
  if (typeof raw === "string") {
    const parsed = Number.parseInt(raw, 10);
    return Number.isFinite(parsed) && parsed >= 0 ? parsed : null;
  }
  if (typeof raw === "number" && Number.isFinite(raw) && raw >= 0) {
    return raw;
  }
  return null;
}

export const knowledgeApi = {
  async summary(): Promise<KnowledgeSummaryResponse> {
    const { data } = await apiClient.get<KnowledgeSummaryResponse>(
      "/api/v1/knowledge/summary",
    );
    return data;
  },

  async listDocuments(
    params: ListKnowledgeDocumentsParams = {},
  ): Promise<KnowledgeDocumentListResult> {
    const response = await apiClient.get<KnowledgeDocumentResponse[]>(
      "/api/v1/knowledge/documents",
      { params },
    );
    return {
      items: response.data,
      total: parseTotalCountHeader(response.headers),
    };
  },

  async getDocument(
    documentId: number,
  ): Promise<KnowledgeDocumentDetailResponse> {
    const { data } = await apiClient.get<KnowledgeDocumentDetailResponse>(
      `/api/v1/knowledge/documents/${documentId}`,
    );
    return data;
  },

  async uploadDocument(
    payload: KnowledgeDocumentCreateRequest,
  ): Promise<KnowledgeDocumentResponse> {
    // Upload + embedding ingestion can take slightly longer than a normal CRUD request.
    const { data } = await apiClient.post<KnowledgeDocumentResponse>(
      "/api/v1/knowledge/documents",
      payload,
      { timeout: 60_000 },
    );
    return data;
  },

  async retryIngestion(
    documentId: number,
  ): Promise<KnowledgeDocumentResponse> {
    const { data } = await apiClient.post<KnowledgeDocumentResponse>(
      `/api/v1/knowledge/documents/${documentId}/ingest`,
      undefined,
      { timeout: 60_000 },
    );
    return data;
  },

  async deleteDocument(documentId: number): Promise<void> {
    await apiClient.delete(`/api/v1/knowledge/documents/${documentId}`);
  },

  async searchChunks(
    payload: KnowledgeSearchRequest,
  ): Promise<KnowledgeSearchResponse> {
    const { data } = await apiClient.post<KnowledgeSearchResponse>(
      "/api/v1/knowledge/search",
      payload,
      { timeout: 30_000 },
    );
    return data;
  },

  async syncSource(
    sourceType: KnowledgeSyncSource,
  ): Promise<KnowledgeSyncResponse> {
    const { data } = await apiClient.post<KnowledgeSyncResponse>(
      `/api/v1/knowledge/sync/${sourceType}`,
      undefined,
      { timeout: 60_000 },
    );
    return data;
  },

  async askRag(payload: RAGQueryRequest): Promise<RAGAnswerResponse> {
    const { data } = await apiClient.post<RAGAnswerResponse>(
      "/api/v1/rag/ask",
      payload,
      { timeout: 45_000 },
    );
    return data;
  },
};
