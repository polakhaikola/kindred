// The app's API client: the backend chosen by this build's profile (src/config), tokens
// in expo-secure-store. Import { api } from '@/api' in screens.

import { configResult } from '@/config';

import { createApiClient, type ApiClient } from './client';
import { secureTokenStore } from './secure-tokens';

const signedOutListeners = new Set<() => void>();

/** Called when the backend refuses the refresh token: the session (src/lib/session.tsx)
 * returns to the login screen. Returns an unsubscribe function. */
export function onSignedOut(listener: () => void): () => void {
  signedOutListeners.add(listener);
  return () => signedOutListeners.delete(listener);
}

export const api: ApiClient | null = configResult.ok
  ? createApiClient({
      baseUrl: configResult.config.apiUrl,
      tokens: secureTokenStore,
      onSignedOut: () => signedOutListeners.forEach((listener) => listener()),
    })
  : null;

export const tokenStore = secureTokenStore;

export { ApiError } from './client';
export { errorMessage } from './errors';
export { tokensFrom } from './tokens';
export type {
  HealthResponse,
  MatchesOut,
  MatchOut,
  MeOut,
  ModesOut,
  ProfileOut,
  ProfileTagOut,
  ProfileUpdate,
  RequestCodeOut,
  TagOut,
  TokenOut,
} from './types';
