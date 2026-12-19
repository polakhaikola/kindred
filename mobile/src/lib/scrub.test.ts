/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { scrubBreadcrumb, scrubEvent, scrubText } from './scrub.ts';

const EMAIL = 'rafi@student.aiub.edu';
const JWT = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.c2lnbmF0dXJl';

test('emails, tokens and codes are replaced', () => {
  const out = scrubText(`no code for ${EMAIL}: 482913, Bearer abc.def ${JWT}`);
  for (const secret of [EMAIL, '482913', 'abc.def', JWT]) assert.ok(!out.includes(secret));
});

test('events keep only what groups the error', () => {
  const out = scrubEvent({
    message: `failed for ${EMAIL}`,
    user: { email: EMAIL },
    extra: { name: 'রুমানা' },
    contexts: { device: { name: "Rumana's phone" } },
    request: { method: 'GET', url: `https://api.test/matches?email=${EMAIL}`, data: 'x' },
    breadcrumbs: [
      { category: 'touch', message: 'রুমানা, 82% in sync' },
      { category: 'console', message: `token ${JWT}` },
      { category: 'navigation', data: { from: '/login', to: '/discover' } },
    ],
    tags: { appEnv: 'staging' },
  });
  const text = JSON.stringify(out);
  for (const secret of [EMAIL, 'রুমানা', 'Rumana', JWT]) assert.ok(!text.includes(secret), secret);
  assert.deepEqual(out.request, { method: 'GET', url: 'https://api.test/matches' });
  assert.equal((out.breadcrumbs as unknown[]).length, 1);
  assert.deepEqual(out.tags, { appEnv: 'staging' });
});

test('only navigation breadcrumbs are kept, without their data', () => {
  assert.equal(scrubBreadcrumb({ category: 'touch', message: 'Say hi to Tanvir' }), null);
  assert.equal(scrubBreadcrumb({ category: 'console', message: 'x' }), null);
  assert.equal(scrubBreadcrumb({ category: 'xhr', data: { url: '/me' } }), null);
  assert.deepEqual(scrubBreadcrumb({ category: 'navigation', data: { to: '/x' } }), {
    category: 'navigation',
    data: undefined,
  });
});
