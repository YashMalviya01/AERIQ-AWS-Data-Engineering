import { describe, expect, it, vi } from 'vitest';
import { ApiClient, normalizeApiBaseUrl } from '../api/client';

function jsonResponse(
  payload: unknown,
  status = 200,
): Response {
  return {
    json: async () => payload,
    status,
  } as Response;
}

describe('centralized API client', () => {
  it('normalizes base URLs and rejects absent or invalid configuration', () => {
    expect(normalizeApiBaseUrl('https://api.example.test/base///')).toBe(
      'https://api.example.test/base',
    );
    expect(() => normalizeApiBaseUrl(undefined)).toThrow(/VITE_API_BASE_URL is required/);
    expect(() => normalizeApiBaseUrl('not a URL')).toThrow(/valid absolute/);
    expect(() => normalizeApiBaseUrl('https://user:pass@example.test')).toThrow(
      /without credentials/,
    );
  });

  it('returns data from a successful API envelope', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({ success: true, data: { status: 'healthy' } }),
    );
    const client = new ApiClient({
      baseUrl: 'https://api.example.test/',
      fetcher,
    });

    await expect(client.get('/api/v1/health')).resolves.toEqual({
      status: 'healthy',
    });
    expect(fetcher).toHaveBeenCalledWith(
      'https://api.example.test/api/v1/health',
      expect.objectContaining({ method: 'GET' }),
    );
  });

  it('preserves structured API errors and HTTP status', async () => {
    const client = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: vi.fn().mockResolvedValue(
        jsonResponse(
          {
            success: false,
            error: {
              code: 'DASHBOARD_NOT_READY',
              message: 'Dashboard data has not been published yet.',
            },
          },
          503,
        ),
      ),
    });

    await expect(client.get('/api/v1/dashboard')).rejects.toMatchObject({
      kind: 'http',
      status: 503,
      code: 'DASHBOARD_NOT_READY',
      message: 'Dashboard data has not been published yet.',
    });
  });

  it('reports network errors without exposing response bodies', async () => {
    const client = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: vi.fn().mockRejectedValue(new TypeError('private request details')),
    });

    await expect(client.get('/api/v1/health')).rejects.toMatchObject({
      kind: 'network',
      message: expect.not.stringContaining('private request details'),
    });
  });

  it('distinguishes request timeouts from caller cancellation', async () => {
    const hangingFetch = vi.fn(
      (_input: RequestInfo | URL, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => {
            reject(new DOMException('Aborted', 'AbortError'));
          });
        }),
    );
    const client = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: hangingFetch,
      timeoutMs: 5,
    });

    await expect(client.get('/api/v1/health')).rejects.toMatchObject({
      kind: 'timeout',
      code: 'REQUEST_TIMEOUT',
    });

    const controller = new AbortController();
    const request = client.get('/api/v1/health', {
      signal: controller.signal,
      timeoutMs: 5_000,
    });
    controller.abort();
    await expect(request).rejects.toMatchObject({ kind: 'cancelled' });
  });

  it('rejects malformed JSON and invalid success envelopes with status', async () => {
    const malformed = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: vi.fn().mockResolvedValue({
        json: async () => {
          throw new SyntaxError('invalid');
        },
        status: 200,
      }),
    });
    const invalidEnvelope = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: vi.fn().mockResolvedValue(jsonResponse({ success: true }, 200)),
    });

    await expect(malformed.get('/api/v1/health')).rejects.toMatchObject({
      kind: 'invalid_json',
      status: 200,
    });
    await expect(invalidEnvelope.get('/api/v1/health')).rejects.toMatchObject({
      kind: 'invalid_envelope',
      status: 200,
    });
  });

  it('uses the access token only for protected POST requests', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      jsonResponse({
        success: true,
        data: {
          execution_id: 'aeriq-run-123',
          status: 'RUNNING',
          started_at: '2026-12-21T09:00:00+00:00',
        },
      }),
    );
    const client = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher,
      accessTokenProvider: () => 'test-access-token',
    });

    await client.post('/api/v1/pipeline/run', {}, { authenticated: true });

    expect(fetcher).toHaveBeenCalledWith(
      'https://api.example.test/api/v1/pipeline/run',
      expect.objectContaining({
        method: 'POST',
        headers: expect.any(Headers),
      }),
    );
    const init = fetcher.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get('Authorization')).toBe(
      'Bearer test-access-token',
    );
  });

  it('rejects protected requests without an access token', async () => {
    const client = new ApiClient({
      baseUrl: 'https://api.example.test',
      fetcher: vi.fn(),
    });
    await expect(
      client.post('/api/v1/pipeline/run', {}, { authenticated: true }),
    ).rejects.toMatchObject({
      status: 401,
      code: 'UNAUTHENTICATED',
    });
  });
});

describe('response body transfer deadlines', () => {
  it.each(['GET', 'POST'])('classifies %s body deadline as timeout rather than invalid JSON', async (method) => {
    vi.useFakeTimers();
    try {
      const fetcher = vi.fn((_input: RequestInfo | URL, init?: RequestInit) => Promise.resolve({
        status: 200,
        json: () => new Promise((_resolve, reject) => {
          init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
        }),
      } as Response));
      const client = new ApiClient({ baseUrl: 'https://api.example.test', fetcher, timeoutMs: 10 });
      const result = (method === 'GET' ? client.get('/dashboard') : client.post('/action', {})).catch(error => error);
      await vi.advanceTimersByTimeAsync(11);
      expect(await result).toMatchObject({ kind: 'timeout', code: 'REQUEST_TIMEOUT' });
    } finally { vi.useRealTimers(); }
  });

  it.each(['GET', 'POST'])('preserves caller cancellation during a %s response body', async (method) => {
    let started!: () => void;
    const ready = new Promise<void>(resolve => { started = resolve; });
    const fetcher = vi.fn((_input: RequestInfo | URL, init?: RequestInit) => Promise.resolve({
      status: 200,
      json: () => new Promise((_resolve, reject) => {
        init?.signal?.addEventListener('abort', () => reject(new DOMException('Aborted', 'AbortError')));
        started();
      }),
    } as Response));
    const client = new ApiClient({ baseUrl: 'https://api.example.test', fetcher });
    const controller = new AbortController();
    const result = (method === 'GET' ? client.get('/dashboard', { signal: controller.signal }) : client.post('/action', {}, { signal: controller.signal })).catch(error => error);
    await ready; controller.abort();
    expect(await result).toMatchObject({ kind: 'cancelled' });
  });

  it('allows a large snapshot body to finish beyond the small-request deadline', async () => {
    const { DASHBOARD_REQUEST_TIMEOUT_MS } = await import('../api/queries');
    vi.useFakeTimers();
    try {
      const fetcher = vi.fn((_input: RequestInfo | URL, init?: RequestInit) => Promise.resolve({
        status: 200,
        json: () => new Promise((resolve, reject) => {
          const timer = setTimeout(() => resolve({ success: true, data: { complete: true } }), 12_000);
          init?.signal?.addEventListener('abort', () => { clearTimeout(timer); reject(new DOMException('Aborted', 'AbortError')); });
        }),
      } as Response));
      const client = new ApiClient({ baseUrl: 'https://api.example.test', fetcher });
      const result = client.get('/dashboard', { timeoutMs: DASHBOARD_REQUEST_TIMEOUT_MS });
      const assertion = expect(result).resolves.toEqual({ complete: true });
      await vi.advanceTimersByTimeAsync(12_000); await assertion;
      expect(fetcher).toHaveBeenCalledTimes(1);
    } finally { vi.useRealTimers(); }
  });
});
