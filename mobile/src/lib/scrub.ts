// Scrubbing for crash reports (day 18). Pure code, so `npm test` covers it under Node.
//
// CLAUDE.md rule 7: crash reports are scrubbed of email, names and chat text before they
// leave the phone. Names and chat text cannot be found by pattern, so the events keep
// nothing that can hold them: no user, request bodies, extra data or breadcrumb data, and
// only navigation and error breadcrumbs (touch breadcrumbs carry on-screen labels such as
// a match's name; console breadcrumbs could carry anything). What is left is passed
// through scrubText.

const EMAIL = /[\w.+-]+@[\w-]+(\.[\w-]+)+/g;
const BEARER = /bearer\s+[\w.~+/=-]+/gi;
const JWT = /eyJ[\w-]+\.[\w-]+\.[\w-]+/g;
const CODE = /(?<!\d)\d{6}(?!\d)/g;

export function scrubText(value: string): string {
  return value
    .replace(EMAIL, '[email]')
    .replace(BEARER, 'Bearer [token]')
    .replace(JWT, '[token]')
    .replace(CODE, '[code]');
}

export function scrubValue<T>(value: T): T {
  if (typeof value === 'string') return scrubText(value) as T;
  if (Array.isArray(value)) return value.map((v) => scrubValue(v)) as T;
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([k, v]) => [k, scrubValue(v)]),
    ) as T;
  }
  return value;
}

type Loose = Record<string, unknown>;

/** For Sentry's beforeSend: drop what can hold personal data, scrub the rest. */
export function scrubEvent<E extends Loose>(event: E): E {
  const out: Loose = { ...event };
  delete out.user;
  delete out.extra;
  delete out.contexts; // device names can be personal ("Rumana's phone")
  const request = out.request as Loose | undefined;
  if (request) {
    const url = typeof request.url === 'string' ? request.url.split('?')[0] : undefined;
    out.request = { method: request.method, url };
  }
  const crumbs = out.breadcrumbs;
  if (Array.isArray(crumbs)) {
    out.breadcrumbs = crumbs.filter(keepBreadcrumb).map((c: Loose) => ({ ...c, data: undefined }));
  }
  return scrubValue(out) as E;
}

const KEPT_CATEGORIES = new Set(['navigation', 'sentry.event', 'sentry.transaction']);

function keepBreadcrumb(crumb: Loose): boolean {
  return typeof crumb.category === 'string' && KEPT_CATEGORIES.has(crumb.category);
}

/** For Sentry's beforeBreadcrumb: null drops the breadcrumb. */
export function scrubBreadcrumb<B extends Loose>(crumb: B): B | null {
  if (!keepBreadcrumb(crumb)) return null;
  return scrubValue({ ...crumb, data: undefined }) as B;
}
