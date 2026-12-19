// What the login screens say when something goes wrong (day 12). Students on slow mobile
// data will see these often, so each one says what happened and what to do next.

import { ApiError } from '../api/client.ts';
import { errorMessage } from '../api/errors.ts';

export type LoginStep = 'email' | 'code';

export type LoginProblem = { message: string; offline: boolean };

function minutes(seconds: number | null): string {
  if (!seconds) return 'a few minutes';
  const m = Math.ceil(seconds / 60);
  return m === 1 ? '1 minute' : `${m} minutes`;
}

export function loginProblem(error: unknown, step: LoginStep): LoginProblem {
  if (error instanceof ApiError) {
    if (error.kind === 'network') {
      return {
        message: "You're offline, or Kindred can't be reached. Check your mobile data or Wi-Fi.",
        offline: true,
      };
    }
    if (error.kind === 'timeout') {
      return {
        message: 'Kindred is slow to answer. If it was asleep it wakes within a minute. Try again.',
        offline: false,
      };
    }
    const code = error.code;
    if (step === 'email' && code === 'not_university_email') {
      return {
        message:
          'Use your university email. During the pilot Kindred is open to AIUB students ' +
          '(…@student.aiub.edu).',
        offline: false,
      };
    }
    if (step === 'email' && code === 'invalid_request') {
      return { message: "That doesn't look like an email address.", offline: false };
    }
    if (step === 'code' && code === 'invalid_code') {
      return {
        message: 'That code is wrong or has expired. Check the newest email, or get a new code.',
        offline: false,
      };
    }
    if (error.status === 429) {
      return {
        message:
          step === 'email'
            ? `Too many codes asked for. Wait ${minutes(error.retryAfterSeconds)} and try again.`
            : `Too many tries. Wait ${minutes(error.retryAfterSeconds)}, then get a new code.`,
        offline: false,
      };
    }
    if (error.status === 503) {
      return {
        message:
          step === 'email'
            ? "We couldn't send the code just now. Try again in a minute."
            : 'Kindred is busy. Try again in a minute.',
        offline: false,
      };
    }
  }
  return { message: errorMessage(error), offline: false };
}
