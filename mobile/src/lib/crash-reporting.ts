// Crash and error reports (day 18) with Sentry, scrubbed on the phone first (src/lib/scrub.ts).
// Off unless the build sets EXPO_PUBLIC_SENTRY_DSN (src/config). No analytics: no session
// tracking, no performance tracing, no screenshots (CLAUDE.md rule 7).

import * as Sentry from '@sentry/react-native';

import { configResult } from '@/config';

import { scrubBreadcrumb, scrubEvent } from './scrub';

let started = false;

export function startCrashReporting(): void {
  if (started || !configResult.ok || !configResult.config.sentryDsn) return;
  Sentry.init({
    dsn: configResult.config.sentryDsn,
    environment: configResult.config.appEnv,
    sendDefaultPii: false,
    enableAutoSessionTracking: false,
    tracesSampleRate: 0,
    attachScreenshot: false,
    attachViewHierarchy: false,
    enableUserInteractionTracing: false,
    beforeSend: (event) => scrubEvent(event as unknown as Record<string, unknown>) as never,
    beforeBreadcrumb: (crumb) =>
      scrubBreadcrumb(crumb as unknown as Record<string, unknown>) as never,
  });
  started = true;
}

export function crashReportingOn(): boolean {
  return started;
}

/** Profile > "Send a test error report": proves reports arrive, and arrive scrubbed. */
export function sendTestError(): void {
  Sentry.captureException(new Error('Kindred test error (sent from Profile)'));
}
