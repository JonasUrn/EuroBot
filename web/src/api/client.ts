function normalizeApiBaseUrl(rawUrl?: string): string {
  const fallback = 'http://localhost:8000';
  if (!rawUrl) return fallback;

  const trimmed = rawUrl.trim();
  if (!trimmed) return fallback;

  const withProtocol = /^https?:\/\//i.test(trimmed)
    ? trimmed
    : `https://${trimmed}`;

  return withProtocol.replace(/\/+$/, '');
}

const API_BASE_URL = normalizeApiBaseUrl(process.env.NEXT_PUBLIC_API_URL);

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

interface FetchOptions extends RequestInit {
  timeout?: number;
  skipAuth?: boolean;
  skipRedirectOn401?: boolean;
}

function parseErrorMessage(responseText: string, status: number): string {
  if (!responseText) return `API error: ${status}`;

  try {
    const parsed = JSON.parse(responseText) as {
      detail?: string | { msg?: string }[];
      message?: string;
      error?: string;
    };

    if (typeof parsed.detail === 'string' && parsed.detail.trim()) {
      return parsed.detail;
    }

    if (Array.isArray(parsed.detail) && parsed.detail.length > 0) {
      const validationMessage = parsed.detail
        .map((item) => item?.msg)
        .filter(
          (msg): msg is string => typeof msg === 'string' && msg.length > 0
        )
        .join(', ');
      if (validationMessage) return validationMessage;
    }

    if (typeof parsed.message === 'string' && parsed.message.trim()) {
      return parsed.message;
    }

    if (typeof parsed.error === 'string' && parsed.error.trim()) {
      return parsed.error;
    }
  } catch {
    // Fall back to plain response text if body is not valid JSON.
  }

  return responseText;
}

export function getTokenKey(): string {
  return typeof window !== 'undefined' &&
    (window as { __FLOWABOT_WIDGET_MODE__?: boolean }).__FLOWABOT_WIDGET_MODE__
    ? 'flowabot_widget_token'
    : 'access_token';
}

function getAuthHeader(): Record<string, string> {
  if (typeof window === 'undefined') return {};
  const token = localStorage.getItem(getTokenKey());
  return token ? { Authorization: `Bearer ${token}` } : {};
}

export async function apiClient<T>(
  endpoint: string,
  options: FetchOptions = {}
): Promise<T> {
  const {
    timeout = 30000,
    skipAuth = false,
    skipRedirectOn401 = false,
    ...fetchOptions
  } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), timeout);

  try {
    const response = await fetch(`${getApiBaseUrl()}${endpoint}`, {
      ...fetchOptions,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...(skipAuth ? {} : getAuthHeader()),
        ...fetchOptions.headers,
      },
    });

    if (!response.ok) {
      if (response.status === 401 && !skipRedirectOn401) {
        if (typeof window !== 'undefined') {
          localStorage.removeItem(getTokenKey());
          if (
            !(window as { __FLOWABOT_WIDGET_MODE__?: boolean })
              .__FLOWABOT_WIDGET_MODE__
          ) {
            window.location.href = '/';
          }
        }
      }
      const errorText = await response.text();
      const contentType = response.headers.get('content-type') || '';
      const isHtml = /text\/html/i.test(contentType) || /^\s*</.test(errorText);
      throw new ApiError(
        response.status,
        isHtml
          ? `API error: ${response.status}`
          : parseErrorMessage(errorText, response.status)
      );
    }

    const text = await response.text();
    if (!text) {
      return undefined as T;
    }

    return JSON.parse(text) as T;
  } finally {
    clearTimeout(timeoutId);
  }
}

export function getApiBaseUrl(): string {
  if (typeof window !== 'undefined') {
    const override = (window as { __FLOWABOT_BACKEND_URL__?: string })
      .__FLOWABOT_BACKEND_URL__;
    if (override) return normalizeApiBaseUrl(override);
  }
  return API_BASE_URL;
}
