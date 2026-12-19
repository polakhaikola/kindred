// Who is signed in (day 12). Tokens live in expo-secure-store (src/api/secure-tokens.ts),
// never AsyncStorage; this keeps only what the screens need in memory.
//
// - On start: tokens on the phone mean signed in; /me fills in the account. Offline, the
//   student stays signed in and /me is tried again later.
// - A refused refresh token (signed out elsewhere, suspended, expired) returns to login.
// - "Said hi" is still mock state for the Discover demo.

import * as Device from 'expo-device';
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { Platform } from 'react-native';

import {
  ApiError,
  api,
  onSignedOut,
  tokenStore,
  tokensFrom,
  type MeOut,
  type RequestCodeOut,
} from '@/api';

export type SessionStatus = 'starting' | 'signedOut' | 'signedIn';

type Session = {
  status: SessionStatus;
  /** The account, once /me has answered. Null while loading or offline. */
  me: MeOut | null;
  requestCode: (email: string) => Promise<RequestCodeOut>;
  verify: (email: string, code: string) => Promise<void>;
  /** Loads /me again, e.g. after giving consent. */
  refreshMe: () => Promise<MeOut | null>;
  signOut: () => Promise<void>;
  /** Deletes the account on the server (day 17), then forgets the tokens. */
  deleteAccount: () => Promise<void>;
  saidHi: string[]; // person ids (mock)
  sayHi: (personId: string) => void;
};

const SessionContext = createContext<Session | null>(null);

function deviceLabel(): string {
  const name = [Device.manufacturer, Device.modelName].filter(Boolean).join(' ');
  return (name || Platform.OS).slice(0, 64);
}

function requireApi() {
  if (!api) throw new Error('This build has no API settings.');
  return api;
}

export function SessionProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<SessionStatus>('starting');
  const [me, setMe] = useState<MeOut | null>(null);
  const [saidHi, setSaidHi] = useState<string[]>([]);

  const reset = useCallback(() => {
    setMe(null);
    setSaidHi([]);
    setStatus('signedOut');
  }, []);

  const refreshMe = useCallback(async (): Promise<MeOut | null> => {
    try {
      const account = await requireApi().get('/me');
      setMe(account);
      return account;
    } catch (error) {
      // 401 after a refused refresh: onSignedOut below has already reset the session.
      if (error instanceof ApiError && error.status === 401) return null;
      throw error;
    }
  }, []);

  // Start: are there tokens on this phone?
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      const tokens = api ? await tokenStore.get().catch(() => null) : null;
      if (cancelled) return;
      if (!tokens) {
        setStatus('signedOut');
        return;
      }
      setStatus('signedIn');
      // Offline or server asleep: stay signed in; screens that need /me can retry.
      await refreshMe().catch(() => undefined);
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshMe]);

  useEffect(() => onSignedOut(reset), [reset]);

  const value = useMemo<Session>(
    () => ({
      status,
      me,
      requestCode: (email) => requireApi().post('/auth/request-code', { email }),
      verify: async (email, code) => {
        const pair = await requireApi().post('/auth/verify', {
          email,
          code,
          device_label: deviceLabel(),
        });
        await tokenStore.set(tokensFrom(pair));
        setStatus('signedIn');
        await refreshMe().catch(() => undefined);
      },
      refreshMe,
      signOut: async () => {
        // Revoke on the server when we can; the phone forgets the tokens either way.
        await requireApi()
          .post('/auth/logout', undefined, { timeoutMs: 5_000 })
          .catch(() => undefined);
        await tokenStore.clear();
        reset();
      },
      deleteAccount: async () => {
        // Throws if the server did not confirm: the account is not gone, so stay signed in.
        await requireApi().delete('/me', { timeoutMs: 70_000 });
        await tokenStore.clear();
        reset();
      },
      saidHi,
      sayHi: (id) => setSaidHi((prev) => (prev.includes(id) ? prev : [...prev, id])),
    }),
    [status, me, saidHi, refreshMe, reset],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const s = useContext(SessionContext);
  if (!s) throw new Error('useSession must be used inside <SessionProvider>');
  return s;
}
