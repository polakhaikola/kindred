// Where the sign-in tokens live. The app uses secureTokenStore (expo-secure-store, see
// secure-tokens.ts); tests use memoryTokenStore. Never AsyncStorage (CLAUDE.md).

import type { TokenOut } from './types';

export type Tokens = { accessToken: string; refreshToken: string };

export interface TokenStore {
  get(): Promise<Tokens | null>;
  set(tokens: Tokens): Promise<void>;
  clear(): Promise<void>;
}

export function tokensFrom(out: TokenOut): Tokens {
  return { accessToken: out.access_token, refreshToken: out.refresh_token };
}

/** Kept in memory only: lost when the app closes. For tests and the web preview. */
export function memoryTokenStore(initial: Tokens | null = null): TokenStore {
  let current = initial;
  return {
    get: async () => current,
    set: async (tokens) => {
      current = tokens;
    },
    clear: async () => {
      current = null;
    },
  };
}

/** Parses what secure-tokens.ts saved; anything unexpected counts as signed out. */
export function parseStoredTokens(raw: string | null): Tokens | null {
  if (!raw) return null;
  try {
    const value: unknown = JSON.parse(raw);
    if (
      typeof value === 'object' &&
      value !== null &&
      'accessToken' in value &&
      'refreshToken' in value &&
      typeof value.accessToken === 'string' &&
      typeof value.refreshToken === 'string' &&
      value.accessToken &&
      value.refreshToken
    ) {
      return { accessToken: value.accessToken, refreshToken: value.refreshToken };
    }
  } catch {
    // fall through: a damaged entry means sign in again
  }
  return null;
}
