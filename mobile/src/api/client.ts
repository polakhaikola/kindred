// A small typed client for the Kindred API. Paths, bodies and responses come from the
// generated schema, so a call that no longer matches the backend fails `npm run typecheck`.
//
// - Every request has a timeout (15 s by default): slow mobile data must not hang a screen.
// - Failures are an ApiError with a kind the screens can explain (see errorMessage).
// - The access token is sent when there is one. On a 401 the client swaps the refresh
//   token for new tokens once and retries. Concurrent 401s share that one refresh: sending
//   the same refresh token twice would look like theft and sign the student out.
//
// No Expo imports here, so `npm test` runs it under Node. Runtime imports need the .ts
// extension for Node.

import { tokensFrom, type TokenStore } from './tokens.ts';
import type { BodyOf, Method, PathsFor, ResponseOf, TokenOut } from './types';

export const DEFAULT_TIMEOUT_MS = 15_000;

export type ApiErrorKind =
  | 'network' // no answer at all: offline, DNS, server down
  | 'timeout' // no answer within the timeout
  | 'cancelled' // the caller aborted
  | 'http' // the server answered with an error status
  | 'bad_response'; // the server answered 2xx with something that is not the expected JSON

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  /** HTTP status for kind "http", otherwise null. */
  readonly status: number | null;
  /** The backend's short error code, e.g. "invalid_code" or "not_university_email". */
  readonly code: string | null;
  /** Seconds from the Retry-After header (429 and 503), if sent. */
  readonly retryAfterSeconds: number | null;

  constructor(
    kind: ApiErrorKind,
    message: string,
    details: { status?: number; code?: string | null; retryAfterSeconds?: number | null } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = details.status ?? null;
    this.code = details.code ?? null;
    this.retryAfterSeconds = details.retryAfterSeconds ?? null;
  }
}

export type RequestOptions = {
  /** Milliseconds before giving up. Default DEFAULT_TIMEOUT_MS. */
  timeoutMs?: number;
  /** Abort from the caller, e.g. when a screen closes. */
  signal?: AbortSignal;
  /** Query string values, e.g. { mode: 'study' } for /matches?mode=study. */
  query?: Record<string, string | number | boolean | undefined>;
  /** Values for {placeholders} in the path, e.g. { slug: 'chess' } for /profile/tags/{slug}. */
  params?: Record<string, string>;
};

type BodyArgs<P extends PathsFor<M>, M extends 'post' | 'patch'> =
  BodyOf<P, M> extends undefined
    ? [body?: undefined, options?: RequestOptions]
    : [body: BodyOf<P, M>, options?: RequestOptions];

/** The path with its {placeholders} filled in (URL-encoded) and the query string added. */
export function buildPath(
  path: string,
  opts: Pick<RequestOptions, 'params' | 'query'> = {},
): string {
  const filled = path.replace(/\{(\w+)\}/g, (_, name: string) => {
    const value = opts.params?.[name];
    if (value === undefined) throw new Error(`${path}: no value for {${name}}`);
    return encodeURIComponent(value);
  });
  const query = Object.entries(opts.query ?? {})
    .filter((entry): entry is [string, string | number | boolean] => entry[1] !== undefined)
    .map(([k, v]) => `${encodeURIComponent(k)}=${encodeURIComponent(String(v))}`)
    .join('&');
  return query ? `${filled}?${query}` : filled;
}

export type ApiClientOptions = {
  baseUrl: string;
  tokens: TokenStore;
  /** Called after a refresh is refused: the tokens are gone and the student must sign in. */
  onSignedOut?: () => void;
  /** For tests. Defaults to the global fetch. */
  fetch?: typeof fetch;
};

export type ApiClient = {
  get<P extends PathsFor<'get'>>(path: P, options?: RequestOptions): Promise<ResponseOf<P, 'get'>>;
  post<P extends PathsFor<'post'>>(
    path: P,
    ...args: BodyArgs<P, 'post'>
  ): Promise<ResponseOf<P, 'post'>>;
  patch<P extends PathsFor<'patch'>>(
    path: P,
    ...args: BodyArgs<P, 'patch'>
  ): Promise<ResponseOf<P, 'patch'>>;
  delete<P extends PathsFor<'delete'>>(
    path: P,
    options?: RequestOptions,
  ): Promise<ResponseOf<P, 'delete'>>;
};

function errorCode(body: unknown): string | null {
  if (typeof body !== 'object' || body === null || !('detail' in body)) return null;
  const { detail } = body;
  if (typeof detail === 'string') return detail;
  // FastAPI's own validation errors are a list; the app only needs to know the input was
  // refused.
  if (Array.isArray(detail)) return 'invalid_request';
  return null;
}

function retryAfter(response: Response): number | null {
  const value = response.headers.get('retry-after');
  if (value === null || !/^\d+$/.test(value.trim())) return null;
  return Number(value);
}

async function readJson(response: Response): Promise<{ ok: true; value: unknown } | { ok: false }> {
  try {
    const text = await response.text();
    return { ok: true, value: text ? JSON.parse(text) : undefined };
  } catch {
    return { ok: false };
  }
}

export function createApiClient(options: ApiClientOptions): ApiClient {
  const { baseUrl, tokens, onSignedOut } = options;
  const doFetch = options.fetch ?? ((...args: Parameters<typeof fetch>) => fetch(...args));
  let refreshing: Promise<boolean> | null = null;

  async function send(
    method: Method,
    path: string,
    body: unknown,
    opts: RequestOptions,
    accessToken: string | null,
  ): Promise<unknown> {
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, opts.timeoutMs ?? DEFAULT_TIMEOUT_MS);
    const onCallerAbort = () => controller.abort();
    if (opts.signal?.aborted) {
      clearTimeout(timer);
      throw new ApiError('cancelled', `${path} was cancelled`);
    }
    opts.signal?.addEventListener('abort', onCallerAbort);

    const headers: Record<string, string> = { Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;

    let response: Response;
    try {
      response = await doFetch(`${baseUrl}${buildPath(path, opts)}`, {
        method: method.toUpperCase(),
        headers,
        body: body === undefined ? undefined : JSON.stringify(body),
        signal: controller.signal,
      });
    } catch {
      if (timedOut) throw new ApiError('timeout', `${method.toUpperCase()} ${path} timed out`);
      if (controller.signal.aborted) throw new ApiError('cancelled', `${path} was cancelled`);
      throw new ApiError('network', `${method.toUpperCase()} ${path} got no answer`);
    } finally {
      clearTimeout(timer);
      opts.signal?.removeEventListener('abort', onCallerAbort);
    }

    if (response.status === 204) return undefined;
    const parsed = await readJson(response);
    if (!response.ok) {
      throw new ApiError('http', `${method.toUpperCase()} ${path} failed: ${response.status}`, {
        status: response.status,
        code: parsed.ok ? errorCode(parsed.value) : null,
        retryAfterSeconds: retryAfter(response),
      });
    }
    if (!parsed.ok || parsed.value === undefined) {
      throw new ApiError('bad_response', `${method.toUpperCase()} ${path}: not JSON`);
    }
    return parsed.value;
  }

  /** True if new tokens were saved. A refused refresh signs out; a network error keeps the
   * tokens so the next try can still work. */
  async function refreshTokens(): Promise<boolean> {
    const current = await tokens.get();
    if (!current) return false;
    try {
      const pair = (await send(
        'post',
        '/auth/refresh',
        { refresh_token: current.refreshToken },
        {},
        null,
      )) as TokenOut;
      await tokens.set(tokensFrom(pair));
      return true;
    } catch (error) {
      if (error instanceof ApiError && error.kind === 'http' && error.status === 401) {
        await tokens.clear();
        onSignedOut?.();
        return false;
      }
      throw error;
    }
  }

  function refreshOnce(): Promise<boolean> {
    refreshing ??= refreshTokens().finally(() => {
      refreshing = null;
    });
    return refreshing;
  }

  async function request(
    method: Method,
    path: string,
    body: unknown,
    opts: RequestOptions = {},
  ): Promise<unknown> {
    const sent = (await tokens.get())?.accessToken ?? null;
    try {
      return await send(method, path, body, opts, sent);
    } catch (error) {
      const expired =
        sent !== null && error instanceof ApiError && error.kind === 'http' && error.status === 401;
      if (!expired) throw error;
      // Another request may have refreshed while this one was in flight.
      const now = (await tokens.get())?.accessToken ?? null;
      if (now === null || now === sent) {
        if (!(await refreshOnce())) throw error;
      }
      const fresh = (await tokens.get())?.accessToken ?? null;
      if (fresh === null) throw error;
      return send(method, path, body, opts, fresh);
    }
  }

  return {
    get: (path, opts) => request('get', path, undefined, opts) as never,
    post: (path, ...[body, opts]) => request('post', path, body, opts) as never,
    patch: (path, ...[body, opts]) => request('patch', path, body, opts) as never,
    delete: (path, opts) => request('delete', path, undefined, opts) as never,
  };
}
