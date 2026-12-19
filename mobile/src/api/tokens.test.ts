/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { memoryTokenStore, parseStoredTokens, tokensFrom } from './tokens.ts';

test('tokensFrom keeps only the two tokens', () => {
  const tokens = tokensFrom({
    access_token: 'a',
    token_type: 'bearer',
    expires_in: 900,
    refresh_token: 'r',
    refresh_expires_in: 2592000,
  });
  assert.deepEqual(tokens, { accessToken: 'a', refreshToken: 'r' });
});

test('the memory store saves and clears', async () => {
  const store = memoryTokenStore();
  assert.equal(await store.get(), null);
  await store.set({ accessToken: 'a', refreshToken: 'r' });
  assert.deepEqual(await store.get(), { accessToken: 'a', refreshToken: 'r' });
  await store.clear();
  assert.equal(await store.get(), null);
});

test('a stored entry round-trips', () => {
  const raw = JSON.stringify({ accessToken: 'a', refreshToken: 'r' });
  assert.deepEqual(parseStoredTokens(raw), { accessToken: 'a', refreshToken: 'r' });
});

test('missing or damaged entries count as signed out', () => {
  for (const raw of [
    null,
    '',
    'not json',
    '{}',
    '{"accessToken":"a"}',
    '{"accessToken":"","refreshToken":"r"}',
    '[]',
    '"a"',
  ]) {
    assert.equal(parseStoredTokens(raw), null, String(raw));
  }
});
