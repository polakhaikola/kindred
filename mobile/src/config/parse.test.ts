/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { API_URLS, parseConfig } from './parse.ts';

test('development without settings uses staging', () => {
  const result = parseConfig({ appEnv: undefined, apiUrl: undefined, isDev: true });
  assert.deepEqual(result, {
    ok: true,
    config: { appEnv: 'staging', apiUrl: API_URLS.staging, sentryDsn: null },
  });
});

test('a release build without EXPO_PUBLIC_APP_ENV is refused, not sent to staging', () => {
  const result = parseConfig({ appEnv: undefined, apiUrl: undefined, isDev: false });
  assert.equal(result.ok, false);
});

test('the staging address is https', () => {
  assert.match(API_URLS.staging ?? '', /^https:\/\//);
});

test('production has no address until it is chosen', () => {
  const result = parseConfig({ appEnv: 'production', apiUrl: undefined, isDev: false });
  assert.equal(result.ok, false);
  assert.match(result.ok ? '' : result.error, /EXPO_PUBLIC_API_URL/);
});

test('EXPO_PUBLIC_API_URL overrides the address and loses trailing slashes', () => {
  const result = parseConfig({
    appEnv: 'local',
    apiUrl: ' http://192.168.1.20:8000/ ',
    isDev: true,
  });
  assert.deepEqual(result, {
    ok: true,
    config: { appEnv: 'local', apiUrl: 'http://192.168.1.20:8000', sentryDsn: null },
  });
});

test('plain http is allowed only for a local backend', () => {
  for (const appEnv of ['staging', 'production']) {
    const result = parseConfig({ appEnv, apiUrl: 'http://example.com', isDev: false });
    assert.equal(result.ok, false, appEnv);
  }
});

test('unknown environments and malformed addresses are refused', () => {
  assert.equal(parseConfig({ appEnv: 'prod', apiUrl: undefined, isDev: true }).ok, false);
  for (const apiUrl of [
    'example.com',
    'ftp://example.com',
    'https://user@example.com',
    'https://',
  ]) {
    assert.equal(parseConfig({ appEnv: 'local', apiUrl, isDev: true }).ok, false, apiUrl);
  }
});

test('crash reports are off without a DSN, and a DSN must be https', () => {
  const on = parseConfig({
    appEnv: 'staging',
    apiUrl: undefined,
    sentryDsn: 'https://k@o1.ingest.sentry.io/2',
    isDev: false,
  });
  assert.equal(on.ok && on.config.sentryDsn, 'https://k@o1.ingest.sentry.io/2');
  const bad = parseConfig({
    appEnv: 'staging',
    apiUrl: undefined,
    sentryDsn: 'http://x',
    isDev: false,
  });
  assert.equal(bad.ok, false);
});
