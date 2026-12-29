export interface ApiError {
  status: number | null;
  message: string;
  code?: string;
  retryAfterSeconds?: number;
  details?: unknown;
  isNetworkError: boolean;
}

export interface HealthResponse {
  status: string;
}

export interface RootInfoResponse {
  project: string;
  version: string;
  environment: string;
  status: string;
}
