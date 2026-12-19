// Which backend this build talks to. Pure code (no Expo imports) so `npm test` can cover it.
//
// Build profiles in eas.json set EXPO_PUBLIC_APP_ENV: development and preview builds use
// staging, production builds use production. EXPO_PUBLIC_API_URL overrides the address,
// for example a backend on your laptop (see .env.example). These values are public: they
// end up inside the app, so never put a secret in an EXPO_PUBLIC_ variable.

export type AppEnv = 'local' | 'staging' | 'production';

export type AppConfig = {
  appEnv: AppEnv;
  apiUrl: string;
  /** Sentry DSN for crash reports (day 18), or null: reports off. A DSN is public. */
  sentryDsn: string | null;
};

export type ConfigResult = { ok: true; config: AppConfig } | { ok: false; error: string };

// Public addresses, one per environment. Production is chosen before the pilot
// (docs/decisions.md); until then a production build shows a settings error instead of
// quietly talking to staging.
export const API_URLS: Record<AppEnv, string | null> = {
  local: null,
  staging: 'https://kindred-api-staging-ig8w.onrender.com',
  production: null,
};

const APP_ENVS: readonly AppEnv[] = ['local', 'staging', 'production'];

// No URL class: React Native's is incomplete, and this is all we need.
const URL_SHAPE = /^(https?):\/\/([^/?#\s@]+)(\/[^?#\s]*)?$/;

export function parseConfig(raw: {
  appEnv: string | undefined;
  apiUrl: string | undefined;
  sentryDsn?: string | undefined;
  isDev: boolean;
}): ConfigResult {
  const envName = raw.appEnv?.trim() || (raw.isDev ? 'staging' : '');
  if (!envName) {
    // A release build without EXPO_PUBLIC_APP_ENV was built outside the eas.json profiles.
    return { ok: false, error: 'This build has no EXPO_PUBLIC_APP_ENV setting.' };
  }
  if (!APP_ENVS.includes(envName as AppEnv)) {
    return { ok: false, error: `Unknown EXPO_PUBLIC_APP_ENV "${envName}".` };
  }
  const appEnv = envName as AppEnv;

  const url = (raw.apiUrl?.trim() || API_URLS[appEnv] || '').replace(/\/+$/, '');
  if (!url) {
    return { ok: false, error: `No API address for ${appEnv}: set EXPO_PUBLIC_API_URL.` };
  }
  const match = URL_SHAPE.exec(url);
  if (!match) {
    return { ok: false, error: `EXPO_PUBLIC_API_URL "${url}" is not an http(s) address.` };
  }
  // Tokens travel in every request: only a backend on your own network may use plain http.
  if (match[1] === 'http' && appEnv !== 'local') {
    return { ok: false, error: `The ${appEnv} API must use https.` };
  }
  const dsn = raw.sentryDsn?.trim() || null;
  if (dsn && !dsn.startsWith('https://')) {
    return { ok: false, error: 'EXPO_PUBLIC_SENTRY_DSN must be an https address.' };
  }
  return { ok: true, config: { appEnv, apiUrl: url, sentryDsn: dsn } };
}
