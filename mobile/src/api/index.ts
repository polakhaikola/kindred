// The app's API client: the backend chosen by this build's profile (src/config), tokens
// in expo-secure-store. Import { api } from '@/api' in screens.

import { configResult } from '@/config';

import { createApiClient, type ApiClient } from './client';
import { secureTokenStore } from './secure-tokens';

export const api: ApiClient | null = configResult.ok
  ? createApiClient({ baseUrl: configResult.config.apiUrl, tokens: secureTokenStore })
  : null;

export { ApiError } from './client';
export { errorMessage } from './errors';
export type { HealthResponse, MeOut, TokenOut } from './types';
