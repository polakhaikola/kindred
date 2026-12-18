// Tokens in the phone's secure storage: the iOS Keychain and the Android Keystore, through
// expo-secure-store. Never AsyncStorage (CLAUDE.md, security plan "Sessions and tokens").
//
// - One entry holding both tokens, so a crash can never leave a new access token next to
//   an old refresh token.
// - iOS: readable after the first unlock (for later background refresh) and never synced
//   to iCloud or restored onto another device (THIS_DEVICE_ONLY).
// - Android: the expo-secure-store config plugin (app.json) keeps these entries out of
//   Google's auto backup.
// - Cached in memory after the first read, so each request does not hit the Keychain.

import { Platform } from 'react-native';
import * as SecureStore from 'expo-secure-store';

import { memoryTokenStore, parseStoredTokens, type TokenStore, type Tokens } from './tokens';

const KEY = 'kindred.session';
const OPTIONS: SecureStore.SecureStoreOptions = {
  keychainAccessible: SecureStore.AFTER_FIRST_UNLOCK_THIS_DEVICE_ONLY,
};

function nativeTokenStore(): TokenStore {
  let cache: Tokens | null | undefined; // undefined: not read yet
  return {
    async get() {
      if (cache === undefined) {
        cache = parseStoredTokens(await SecureStore.getItemAsync(KEY, OPTIONS));
      }
      return cache;
    },
    async set(tokens) {
      await SecureStore.setItemAsync(KEY, JSON.stringify(tokens), OPTIONS);
      cache = tokens;
    },
    async clear() {
      cache = null;
      await SecureStore.deleteItemAsync(KEY, OPTIONS);
    },
  };
}

// expo-secure-store has no web version. The web preview keeps tokens in memory only,
// never in localStorage.
export const secureTokenStore: TokenStore =
  Platform.OS === 'web' ? memoryTokenStore() : nativeTokenStore();
