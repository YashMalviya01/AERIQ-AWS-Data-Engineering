export type ApiErrorKind =
  | 'configuration'
  | 'network'
  | 'timeout'
  | 'cancelled'
  | 'http'
  | 'invalid_json'
  | 'invalid_envelope'
  | 'invalid_response'
  | 'invalid_snapshot';

export class ApiClientError extends Error {
  constructor(
    message: string,
    readonly kind: ApiErrorKind,
    readonly status: number | null = null,
    readonly code: string | null = null,
  ) {
    super(message);
    this.name = 'ApiClientError';
  }
}

export interface ApiRequestOptions {
  signal?: AbortSignal;
  timeoutMs?: number;
  headers?: HeadersInit;
  authenticated?: boolean;
}

interface ApiClientOptions {
  baseUrl?: string | (() => string | undefined);
  timeoutMs?: number;
  fetcher?: typeof fetch;
  accessTokenProvider?: () => string | null | undefined;
}

const DEFAULT_TIMEOUT_MS = 10_000;

export function normalizeApiBaseUrl(value: string | undefined): string {
  if (!value?.trim()) {
    throw new ApiClientError(
      'VITE_API_BASE_URL is required. Set it in the frontend environment before loading public API data.',
      'configuration',
    );
  }

  let url: URL;
  try {
    url = new URL(value.trim());
  } catch {
    throw new ApiClientError(
      'VITE_API_BASE_URL must be a valid absolute HTTP or HTTPS URL.',
      'configuration',
    );
  }

  if (
    !['http:', 'https:'].includes(url.protocol) ||
    url.username ||
    url.password ||
    url.search ||
    url.hash
  ) {
    throw new ApiClientError(
      'VITE_API_BASE_URL must be an HTTP or HTTPS URL without credentials, query parameters, or a fragment.',
      'configuration',
    );
  }

  return `${url.origin}${url.pathname.replace(/\/+$/, '')}`;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function readEnvelope<T>(
  value: unknown,
  status: number,
): T {
  if (!isRecord(value) || typeof value.success !== 'boolean') {
    throw new ApiClientError(
      'The API returned an invalid response envelope.',
      'invalid_envelope',
      status,
      'INVALID_RESPONSE_ENVELOPE',
    );
  }

  if (value.success === false) {
    if (
      !isRecord(value.error) ||
      typeof value.error.code !== 'string' ||
      typeof value.error.message !== 'string'
    ) {
      throw new ApiClientError(
        'The API returned an invalid error envelope.',
        'invalid_envelope',
        status,
        'INVALID_RESPONSE_ENVELOPE',
      );
    }

    throw new ApiClientError(
      value.error.message,
      'http',
      status,
      value.error.code,
    );
  }

  if (!('data' in value)) {
    throw new ApiClientError(
      'The API success envelope is missing data.',
      'invalid_envelope',
      status,
      'INVALID_RESPONSE_ENVELOPE',
    );
  }

  if (status < 200 || status >= 300) {
    throw new ApiClientError(
      `The API returned HTTP ${status}.`,
      'http',
      status,
      'HTTP_ERROR',
    );
  }

  return value.data as T;
}

export class ApiClient {
  private readonly baseUrl: () => string | undefined;
  private readonly timeoutMs: number;
  private readonly fetcher?: typeof fetch;
  private accessTokenProvider?: () => string | null | undefined;

  constructor(options: ApiClientOptions = {}) {
    this.baseUrl =
      typeof options.baseUrl === 'function'
        ? options.baseUrl
        : () => options.baseUrl ?? import.meta.env.VITE_API_BASE_URL;
    this.timeoutMs = options.timeoutMs ?? DEFAULT_TIMEOUT_MS;
    this.fetcher = options.fetcher;
    this.accessTokenProvider = options.accessTokenProvider;
  }

  setAccessTokenProvider(
    provider: () => string | null | undefined,
  ): void {
    this.accessTokenProvider = provider;
  }

  private authenticatedHeaders(options: ApiRequestOptions): Headers {
    const headers = new Headers(options.headers);
    headers.set('Accept', 'application/json');
    if (options.authenticated) {
      const accessToken = this.accessTokenProvider?.();
      if (!accessToken) {
        throw new ApiClientError(
          'Sign in again because the authenticated session is unavailable.',
          'http',
          401,
          'UNAUTHENTICATED',
        );
      }
      headers.set('Authorization', `Bearer ${accessToken}`);
    }
    return headers;
  }

  async get<T>(path: string, options: ApiRequestOptions = {}): Promise<T> {
    const baseUrl = normalizeApiBaseUrl(this.baseUrl());
    const timeoutMs = options.timeoutMs ?? this.timeoutMs;
    if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) {
      throw new ApiClientError(
        'The API request timeout must be a positive number of milliseconds.',
        'configuration',
      );
    }

    if (options.signal?.aborted) {
      throw new ApiClientError('The API request was cancelled.', 'cancelled');
    }

    const controller = new AbortController();
    const abortFromCaller = () => controller.abort(options.signal?.reason);
    options.signal?.addEventListener('abort', abortFromCaller, { once: true });

    let timedOut = false;
    const timeoutId = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);

    try {
      const headers = this.authenticatedHeaders(options);
      const fetcher = this.fetcher ?? globalThis.fetch;
      const response = await fetcher(
        `${baseUrl}/${path.replace(/^\/+/, '')}`,
        {
          method: 'GET',
          headers,
          signal: controller.signal,
        },
      );

      let payload: unknown;
      try {
        payload = await response.json();
      } catch (error) {
        // An interrupted response body is a transport failure, not malformed JSON.
        if (controller.signal.aborted || error instanceof TypeError) throw error;
        throw new ApiClientError(
          'The API response was not valid JSON.',
          'invalid_json',
          response.status,
          'INVALID_JSON',
        );
      }

      return readEnvelope<T>(payload, response.status);
    } catch (error) {
      if (error instanceof ApiClientError) {
        throw error;
      }
      if (timedOut) {
        throw new ApiClientError(
          `The API request timed out after ${timeoutMs} ms.`,
          'timeout',
          null,
          'REQUEST_TIMEOUT',
        );
      }
      if (options.signal?.aborted || controller.signal.aborted) {
        throw new ApiClientError('The API request was cancelled.', 'cancelled');
      }
      throw new ApiClientError(
        'The API could not be reached. Check the network connection and try again.',
        'network',
        null,
        'NETWORK_ERROR',
      );
    } finally {
      clearTimeout(timeoutId);
      options.signal?.removeEventListener('abort', abortFromCaller);
    }
  }

  async post<T>(
      path: string,
      body: unknown,
      options: ApiRequestOptions = {},
    ): Promise<T> {
      const baseUrl = normalizeApiBaseUrl(this.baseUrl());
      const timeoutMs = options.timeoutMs ?? this.timeoutMs;
      if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) {
        throw new ApiClientError(
          'The API request timeout must be a positive number of milliseconds.',
          'configuration',
        );
      }
      if (options.signal?.aborted) {
        throw new ApiClientError('The API request was cancelled.', 'cancelled');
      }

      const controller = new AbortController();
      const abortFromCaller = () => controller.abort(options.signal?.reason);
      options.signal?.addEventListener('abort', abortFromCaller, { once: true });
      let timedOut = false;
      const timeoutId = setTimeout(() => {
        timedOut = true;
        controller.abort();
      }, timeoutMs);

      try {
        const headers = this.authenticatedHeaders(options);
        headers.set('Content-Type', 'application/json');
        const fetcher = this.fetcher ?? globalThis.fetch;
        const response = await fetcher(
          `${baseUrl}/${path.replace(/^\/+/, '')}`,
          {
            method: 'POST',
            headers,
            body: JSON.stringify(body),
            signal: controller.signal,
          },
        );

        let payload: unknown;
        try {
          payload = await response.json();
        } catch (error) {
          if (controller.signal.aborted || error instanceof TypeError) throw error;
          throw new ApiClientError(
            'The API response was not valid JSON.',
            'invalid_json',
            response.status,
            'INVALID_JSON',
          );
        }
        return readEnvelope<T>(payload, response.status);
      } catch (error) {
        if (error instanceof ApiClientError) throw error;
        if (timedOut) {
          throw new ApiClientError(
            `The API request timed out after ${timeoutMs} ms.`,
            'timeout',
            null,
            'REQUEST_TIMEOUT',
          );
        }
        if (options.signal?.aborted || controller.signal.aborted) {
          throw new ApiClientError('The API request was cancelled.', 'cancelled');
        }
        throw new ApiClientError(
          'The API could not be reached. Check the network connection and try again.',
          'network',
          null,
          'NETWORK_ERROR',
        );
      } finally {
        clearTimeout(timeoutId);
        options.signal?.removeEventListener('abort', abortFromCaller);
      }
    }
  }

export const apiClient = new ApiClient();
