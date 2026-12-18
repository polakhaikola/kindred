// Plain-language text for an ApiError. Screens may add their own wording for codes they
// expect (the login screens on day 12); this covers the rest.

import { ApiError } from './client.ts';

const BY_CODE: Record<string, string> = {
  not_university_email: 'Use your university email address.',
  invalid_code: 'That code is wrong or has expired. Check it, or ask for a new one.',
  not_authenticated: 'Please sign in again.',
  invalid_refresh_token: 'Please sign in again.',
  invalid_request: 'Something in the form is not right. Check it and try again.',
};

export function errorMessage(error: unknown): string {
  if (!(error instanceof ApiError)) return 'Something went wrong. Try again.';
  switch (error.kind) {
    case 'network':
      return "Can't reach Kindred. Check your internet connection and try again.";
    case 'timeout':
      return 'Kindred is taking too long to answer. Try again in a moment.';
    case 'cancelled':
      return 'Cancelled.';
    case 'bad_response':
      return 'Kindred sent an answer the app did not understand. Try again later.';
    case 'http':
      break;
  }
  if (error.code && BY_CODE[error.code]) return BY_CODE[error.code] as string;
  if (error.status === 429) {
    return error.retryAfterSeconds
      ? `Too many tries. Wait ${Math.ceil(error.retryAfterSeconds / 60)} min and try again.`
      : 'Too many tries. Wait a few minutes and try again.';
  }
  if (error.status !== null && error.status >= 500) {
    return 'Kindred is having trouble right now. Try again in a few minutes.';
  }
  return 'Something went wrong. Try again.';
}
