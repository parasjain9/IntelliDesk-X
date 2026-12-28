import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

import { clearAccessToken, getAccessToken } from "@/auth/tokenStorage";
import type { ApiError } from "@/types/api";

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL;
export const API_BASE_URL = (rawBaseUrl && rawBaseUrl.trim() ? rawBaseUrl : "http://localhost:8000").replace(
  /\/+$/,
  "",
);

type UnauthorizedHandler = () => void;
let unauthorizedHandler: UnauthorizedHandler | null = null;

export function setUnauthorizedHandler(handler: UnauthorizedHandler | null): void {
  unauthorizedHandler = handler;
}

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  timeout: 15_000,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

apiClient.interceptors.request.use((config: InternalAxiosRequestConfig) => {
  const token = getAccessToken();
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

function extractErrorMessage(data: unknown, fallback: string): string {
  if (typeof data === "string" && data.trim()) {
    return data;
  }
  if (data && typeof data === "object") {
    const record = data as Record<string, unknown>;
    if (typeof record.detail === "string" && record.detail.trim()) {
      return record.detail;
    }
    if (Array.isArray(record.detail) && record.detail.length > 0) {
      const first = record.detail[0] as Record<string, unknown>;
      if (first && typeof first.msg === "string") {
        return first.msg;
      }
    }
  }
  return fallback;
}

export function normalizeApiError(error: unknown): ApiError {
  if (axios.isAxiosError(error)) {
    const axiosErr = error as AxiosError<unknown>;
    if (!axiosErr.response) {
      return {
        status: null,
        message: "Unable to reach the IntelliDesk X API server. Verify the backend is running.",
        isNetworkError: true,
      };
    }

    const { status, data } = axiosErr.response;
    const defaultMsg =
      status >= 500
        ? "A server error occurred. Please try again later."
        : status === 403
          ? "You do not have permission to perform this action."
          : status === 401
            ? "Your session is invalid or has expired."
            : "The request could not be completed.";

    return {
      status,
      message: extractErrorMessage(data, defaultMsg),
      details: data,
      isNetworkError: false,
    };
  }

  return {
    status: null,
    message: error instanceof Error ? error.message : "An unexpected error occurred.",
    isNetworkError: false,
  };
}

apiClient.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (axios.isAxiosError(error) && error.response?.status === 401) {
      const requestUrl = error.config?.url ?? "";
      // Avoid triggering global logout on failed login attempts.
      if (!requestUrl.includes("/api/v1/auth/login")) {
        clearAccessToken();
        unauthorizedHandler?.();
      }
    }
    return Promise.reject(normalizeApiError(error));
  },
);
