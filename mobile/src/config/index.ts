import { parseConfig } from './parse';

// Expo inlines EXPO_PUBLIC_ variables only when written exactly as process.env.NAME
// (no destructuring, no process.env[name]).
export const configResult = parseConfig({
  appEnv: process.env.EXPO_PUBLIC_APP_ENV,
  apiUrl: process.env.EXPO_PUBLIC_API_URL,
  sentryDsn: process.env.EXPO_PUBLIC_SENTRY_DSN,
  isDev: __DEV__,
});

export type { AppConfig, AppEnv } from './parse';
