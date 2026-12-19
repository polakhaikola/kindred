/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { ApiError } from '../api/client.ts';
import { loginProblem } from './login-errors.ts';

const http = (
  status: number,
  code: string | null = null,
  retryAfterSeconds: number | null = null,
) => new ApiError('http', 'x', { status, code, retryAfterSeconds });

test('no connection is an offline problem', () => {
  const p = loginProblem(new ApiError('network', 'x'), 'email');
  assert.equal(p.offline, true);
  assert.match(p.message, /mobile data or Wi-Fi/);
});

test('a sleeping server explains the wait', () => {
  assert.match(loginProblem(new ApiError('timeout', 'x'), 'code').message, /wakes within a minute/);
});

test('a non-university email names the pilot domain', () => {
  assert.match(
    loginProblem(http(422, 'not_university_email'), 'email').message,
    /student\.aiub\.edu/,
  );
});

test('a wrong code says how to recover', () => {
  assert.match(loginProblem(http(400, 'invalid_code'), 'code').message, /get a new code/);
});

test('rate limits say how long to wait', () => {
  assert.match(loginProblem(http(429, null, 3600), 'email').message, /Wait 60 minutes/);
  assert.match(loginProblem(http(429, null, 30), 'code').message, /Wait 1 minute,/);
  assert.match(loginProblem(http(429), 'code').message, /a few minutes/);
});

test('email trouble on the server is a retry', () => {
  assert.match(
    loginProblem(http(503, 'try_again_later'), 'email').message,
    /couldn't send the code/,
  );
});

test('anything else falls back to the generic text', () => {
  assert.equal(loginProblem(new Error('x'), 'email').message, 'Something went wrong. Try again.');
});
