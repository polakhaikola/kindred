/// <reference types="node" />
// eas.json and app.json are checked here so a profile can never point at the wrong backend
// and the app can never ask for location, phone number or contacts (CLAUDE.md rule 2).
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const read = (name: string) =>
  JSON.parse(readFileSync(new URL(`../../${name}`, import.meta.url), 'utf8'));

test('each EAS build profile names its backend', () => {
  const profiles = read('eas.json').build;
  assert.equal(profiles.development.env.EXPO_PUBLIC_APP_ENV, 'staging');
  assert.equal(profiles.preview.env.EXPO_PUBLIC_APP_ENV, 'staging');
  assert.equal(profiles.production.env.EXPO_PUBLIC_APP_ENV, 'production');
  for (const name of ['development', 'preview']) {
    assert.equal(profiles[name].android.buildType, 'apk', `${name} installs as an APK`);
    assert.equal(profiles[name].distribution, 'internal');
  }
});

test('builds never try to upload source maps to Sentry (no auth token on EAS)', () => {
  const profiles = read('eas.json').build;
  for (const name of ['development', 'preview', 'production']) {
    assert.equal(profiles[name].env.SENTRY_DISABLE_AUTO_UPLOAD, 'true', name);
  }
});

test('Android never gets location, phone or contacts permissions', () => {
  const blocked: string[] = read('app.json').expo.android.blockedPermissions;
  for (const permission of [
    'ACCESS_FINE_LOCATION',
    'ACCESS_COARSE_LOCATION',
    'ACCESS_BACKGROUND_LOCATION',
    'READ_PHONE_STATE',
    'READ_PHONE_NUMBERS',
    'READ_CONTACTS',
  ]) {
    assert.ok(blocked.includes(`android.permission.${permission}`), permission);
  }
});

test('tokens stay out of Android backups (expo-secure-store plugin)', () => {
  const plugins: unknown[] = read('app.json').expo.plugins;
  assert.ok(plugins.includes('expo-secure-store'));
});
