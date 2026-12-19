/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError, buildPath, createApiClient } from './client.ts';
import { errorMessage } from './errors.ts';
import { memoryTokenStore, type Tokens } from './tokens.ts';

const BASE = 'https://api.test';

type Call = { url: string; method: string; headers: Record<string, string>; body: unknown };

function json(status: number, body: unknown, headers: Record<string, string> = {}): Response {
  return new Response(body === undefined ? null : JSON.stringify(body), {
    status,
    headers: { 'content-type': 'application/json', ...headers },
  });
}

/** A fake server: `handle` answers each request; every call is recorded. */
function fakeFetch(handle: (call: Call) => Response | Promise<Response>) {
  const calls: Call[] = [];
  const fetchFn = (async (input: string | URL | Request, init?: RequestInit) => {
    const call: Call = {
      url: String(input),
      method: init?.method ?? 'GET',
      headers: (init?.headers ?? {}) as Record<string, string>,
      body: typeof init?.body === 'string' ? JSON.parse(init.body) : undefined,
    };
    calls.push(call);
    return handle(call);
  }) as typeof fetch;
  return { calls, fetchFn };
}

/** A server that never answers, but stops when the request is aborted, like real fetch. */
const hangingFetch = ((_input: string | URL | Request, init?: RequestInit) =>
  new Promise<Response>((_resolve, reject) => {
    const abort = () => reject(new DOMException('The operation was aborted.', 'AbortError'));
    if (init?.signal?.aborted) abort();
    init?.signal?.addEventListener('abort', abort);
  })) as typeof fetch;

const signedIn: Tokens = { accessToken: 'access-1', refreshToken: 'refresh-1' };
const newPair = {
  access_token: 'access-2',
  token_type: 'bearer',
  expires_in: 900,
  refresh_token: 'refresh-2',
  refresh_expires_in: 2592000,
};

async function rejection(promise: Promise<unknown>): Promise<ApiError> {
  try {
    await promise;
  } catch (error) {
    assert.ok(error instanceof ApiError, `expected an ApiError, got ${String(error)}`);
    return error;
  }
  assert.fail('expected the call to fail');
}

test('GET /health returns the JSON body', async () => {
  const { calls, fetchFn } = fakeFetch(() => json(200, { status: 'ok' }));
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  assert.deepEqual(await api.get('/health'), { status: 'ok' });
  assert.equal(calls[0]?.url, `${BASE}/health`);
  assert.equal(calls[0]?.method, 'GET');
  assert.equal(calls[0]?.headers.Authorization, undefined, 'no token when signed out');
});

test('POST sends a JSON body', async () => {
  const sent = { status: 'sent', expires_in_seconds: 600, resend_after_seconds: 60 };
  const { calls, fetchFn } = fakeFetch(() => json(202, sent));
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  assert.deepEqual(await api.post('/auth/request-code', { email: 'a@student.aiub.edu' }), sent);
  assert.equal(calls[0]?.method, 'POST');
  assert.equal(calls[0]?.headers['Content-Type'], 'application/json');
  assert.deepEqual(calls[0]?.body, { email: 'a@student.aiub.edu' });
});

test('query values and path placeholders are encoded', async () => {
  assert.equal(buildPath('/matches', { query: { mode: 'study' } }), '/matches?mode=study');
  assert.equal(buildPath('/matches', { query: { mode: undefined } }), '/matches');
  assert.equal(
    buildPath('/profile/tags/{slug}', { params: { slug: 'a/b c' } }),
    '/profile/tags/a%2Fb%20c',
  );
  assert.throws(() => buildPath('/profile/tags/{slug}'), /no value for \{slug\}/);

  const { calls, fetchFn } = fakeFetch(() => new Response(null, { status: 204 }));
  const api = createApiClient({
    baseUrl: BASE,
    tokens: memoryTokenStore(signedIn),
    fetch: fetchFn,
  });
  await api.delete('/profile/tags/{slug}', { params: { slug: 'chess' } });
  assert.equal(calls[0]?.url, `${BASE}/profile/tags/chess`);
  assert.equal(calls[0]?.method, 'DELETE');
});

test('PATCH sends a JSON body', async () => {
  const { calls, fetchFn } = fakeFetch(() => json(200, {}));
  const api = createApiClient({
    baseUrl: BASE,
    tokens: memoryTokenStore(signedIn),
    fetch: fetchFn,
  });
  await api.patch('/profile', { display_name: 'রুমানা' });
  assert.equal(calls[0]?.method, 'PATCH');
  assert.deepEqual(calls[0]?.body, { display_name: 'রুমানা' });
});

test('204 No Content resolves to undefined', async () => {
  const { fetchFn } = fakeFetch(() => new Response(null, { status: 204 }));
  const api = createApiClient({
    baseUrl: BASE,
    tokens: memoryTokenStore(signedIn),
    fetch: fetchFn,
  });

  assert.equal(await api.post('/auth/logout'), undefined);
});

test('error responses carry the status, the backend code and Retry-After', async () => {
  const { fetchFn } = fakeFetch(() =>
    json(429, { detail: 'too_many_requests' }, { 'retry-after': '120' }),
  );
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  const error = await rejection(api.post('/auth/request-code', { email: 'a@student.aiub.edu' }));
  assert.equal(error.kind, 'http');
  assert.equal(error.status, 429);
  assert.equal(error.code, 'too_many_requests');
  assert.equal(error.retryAfterSeconds, 120);
});

test("FastAPI's validation errors become invalid_request", async () => {
  const { fetchFn } = fakeFetch(() => json(422, { detail: [{ loc: ['body', 'email'] }] }));
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  const error = await rejection(api.post('/auth/request-code', { email: '' }));
  assert.equal(error.code, 'invalid_request');
});

test('a 2xx answer that is not JSON is a bad_response', async () => {
  const { fetchFn } = fakeFetch(() => new Response('<html>proxy page</html>', { status: 200 }));
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  assert.equal((await rejection(api.get('/health'))).kind, 'bad_response');
});

test('no answer at all is a network error', async () => {
  const fetchFn = (async () => {
    throw new TypeError('Network request failed');
  }) as typeof fetch;
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  assert.equal((await rejection(api.get('/health'))).kind, 'network');
});

test('a slow server times out', async () => {
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: hangingFetch });

  const error = await rejection(api.get('/health', { timeoutMs: 20 }));
  assert.equal(error.kind, 'timeout');
});

test('the caller can cancel', async () => {
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: hangingFetch });
  const controller = new AbortController();

  const pending = api.get('/health', { signal: controller.signal });
  controller.abort();
  assert.equal((await rejection(pending)).kind, 'cancelled');
});

test('the caller can cancel a request in flight', async () => {
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: hangingFetch });
  const controller = new AbortController();

  const pending = api.get('/health', { signal: controller.signal });
  setTimeout(() => controller.abort(), 10);
  assert.equal((await rejection(pending)).kind, 'cancelled');
});

test('the access token is sent as a bearer token', async () => {
  const { calls, fetchFn } = fakeFetch(() => json(200, { status: 'ok' }));
  const api = createApiClient({
    baseUrl: BASE,
    tokens: memoryTokenStore(signedIn),
    fetch: fetchFn,
  });

  await api.get('/health');
  assert.equal(calls[0]?.headers.Authorization, 'Bearer access-1');
});

test('an expired access token is refreshed once, saved, and the request retried', async () => {
  const tokens = memoryTokenStore(signedIn);
  const { calls, fetchFn } = fakeFetch((call) => {
    if (call.url.endsWith('/auth/refresh')) return json(200, newPair);
    return call.headers.Authorization === 'Bearer access-2'
      ? json(200, { status: 'ok' })
      : json(401, { detail: 'not_authenticated' });
  });
  const api = createApiClient({ baseUrl: BASE, tokens, fetch: fetchFn });

  assert.deepEqual(await api.get('/health'), { status: 'ok' });
  assert.deepEqual(
    calls.map((c) => c.url.replace(BASE, '')),
    ['/health', '/auth/refresh', '/health'],
  );
  assert.deepEqual(calls[1]?.body, { refresh_token: 'refresh-1' });
  assert.equal(calls[1]?.headers.Authorization, undefined, 'refresh sends no access token');
  assert.deepEqual(await tokens.get(), { accessToken: 'access-2', refreshToken: 'refresh-2' });
});

test('concurrent 401s share one refresh (a second one would revoke the session)', async () => {
  const tokens = memoryTokenStore(signedIn);
  const { calls, fetchFn } = fakeFetch(async (call) => {
    if (call.url.endsWith('/auth/refresh')) {
      await new Promise((r) => setTimeout(r, 10));
      return json(200, newPair);
    }
    return call.headers.Authorization === 'Bearer access-2'
      ? json(200, { status: 'ok' })
      : json(401, { detail: 'not_authenticated' });
  });
  const api = createApiClient({ baseUrl: BASE, tokens, fetch: fetchFn });

  await Promise.all([api.get('/health'), api.get('/health'), api.get('/health')]);
  assert.equal(calls.filter((c) => c.url.endsWith('/auth/refresh')).length, 1);
});

test('a refused refresh clears the tokens and signs out', async () => {
  const tokens = memoryTokenStore(signedIn);
  let signedOut = 0;
  const { calls, fetchFn } = fakeFetch((call) =>
    call.url.endsWith('/auth/refresh')
      ? json(401, { detail: 'invalid_refresh_token' })
      : json(401, { detail: 'not_authenticated' }),
  );
  const api = createApiClient({
    baseUrl: BASE,
    tokens,
    fetch: fetchFn,
    onSignedOut: () => signedOut++,
  });

  const error = await rejection(api.get('/me'));
  assert.equal(error.status, 401);
  assert.equal(await tokens.get(), null);
  assert.equal(signedOut, 1);
  assert.equal(calls.length, 2, 'no retry after a refused refresh');
});

test('a network error during refresh keeps the tokens', async () => {
  const tokens = memoryTokenStore(signedIn);
  const fetchFn = (async (input: string | URL | Request) => {
    if (String(input).endsWith('/auth/refresh')) throw new TypeError('Network request failed');
    return json(401, { detail: 'not_authenticated' });
  }) as typeof fetch;
  const api = createApiClient({ baseUrl: BASE, tokens, fetch: fetchFn });

  assert.equal((await rejection(api.get('/me'))).kind, 'network');
  assert.deepEqual(await tokens.get(), signedIn);
});

test('a 401 while signed out is not refreshed', async () => {
  const { calls, fetchFn } = fakeFetch(() => json(401, { detail: 'not_authenticated' }));
  const api = createApiClient({ baseUrl: BASE, tokens: memoryTokenStore(), fetch: fetchFn });

  assert.equal((await rejection(api.get('/me'))).code, 'not_authenticated');
  assert.equal(calls.length, 1);
});

test('error messages are plain language and never echo the server text', () => {
  assert.match(errorMessage(new ApiError('network', 'x')), /internet connection/);
  assert.match(errorMessage(new ApiError('timeout', 'x')), /too long/);
  assert.match(
    errorMessage(new ApiError('http', 'x', { status: 422, code: 'not_university_email' })),
    /university email/,
  );
  assert.match(
    errorMessage(new ApiError('http', 'x', { status: 429, retryAfterSeconds: 90 })),
    /Wait 2 min/,
  );
  assert.match(errorMessage(new ApiError('http', 'x', { status: 503 })), /trouble/);
  assert.equal(
    errorMessage(new ApiError('http', 'x', { status: 418, code: 'some_new_code' })),
    'Something went wrong. Try again.',
  );
  assert.equal(errorMessage(new Error('boom')), 'Something went wrong. Try again.');
});
