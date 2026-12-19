// The signed-in student's profile and today's matches, shared by the tabs so Today and
// Discover make one request between them. Loaded from the API; nothing is stored on the
// phone.

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import { ApiError, api, errorMessage, type MatchesOut, type ProfileOut } from '@/api';

export type MatchMode = 'friends' | 'study';

export type MatchesState =
  | { state: 'idle' | 'loading' }
  | { state: 'ready'; result: MatchesOut }
  | { state: 'needsProfile' }
  | { state: 'error'; message: string };

export type ProfileState =
  | { state: 'idle' | 'loading' }
  | { state: 'ready'; profile: ProfileOut | null } // null: not set up yet
  | { state: 'error'; message: string };

type StudentData = {
  profile: ProfileState;
  loadProfile: (force?: boolean) => Promise<void>;
  /** After the profile changed on this phone: show it at once and make new matches. */
  profileSaved: (profile: ProfileOut) => void;
  /** After tags or modes changed: matches are made again on next view. */
  matchesStale: () => void;
  matches: Record<MatchMode, MatchesState>;
  loadMatches: (mode: MatchMode, force?: boolean) => Promise<void>;
};

const Context = createContext<StudentData | null>(null);

const IDLE: Record<MatchMode, MatchesState> = {
  friends: { state: 'idle' },
  study: { state: 'idle' },
};

export function StudentDataProvider({ children }: { children: ReactNode }) {
  const [profile, setProfile] = useState<ProfileState>({ state: 'idle' });
  const [matches, setMatches] = useState<Record<MatchMode, MatchesState>>(IDLE);
  // What is loaded or loading right now, read without waiting for a render.
  const busy = useRef<Set<string>>(new Set());
  const loaded = useRef<Set<string>>(new Set());

  const loadProfile = useCallback(async (force = false) => {
    if (!api || busy.current.has('profile') || (!force && loaded.current.has('profile'))) return;
    busy.current.add('profile');
    // A reload keeps showing what is there; only the first load shows a spinner.
    setProfile((prev) => (prev.state === 'ready' ? prev : { state: 'loading' }));
    try {
      setProfile({ state: 'ready', profile: await api.get('/profile') });
      loaded.current.add('profile');
    } catch (error) {
      if (error instanceof ApiError && error.code === 'profile_not_found') {
        setProfile({ state: 'ready', profile: null });
        loaded.current.add('profile');
      } else {
        setProfile({ state: 'error', message: errorMessage(error) });
      }
    } finally {
      busy.current.delete('profile');
    }
  }, []);

  const loadMatches = useCallback(async (mode: MatchMode, force = false) => {
    if (!api || busy.current.has(mode) || (!force && loaded.current.has(mode))) return;
    busy.current.add(mode);
    const set = (value: MatchesState) => setMatches((prev) => ({ ...prev, [mode]: value }));
    set({ state: 'loading' });
    try {
      // The free staging server may be waking up: give it time.
      const result = await api.get('/matches', { query: { mode }, timeoutMs: 70_000 });
      set({ state: 'ready', result });
      loaded.current.add(mode);
    } catch (error) {
      if (error instanceof ApiError && error.code === 'profile_not_found') {
        set({ state: 'needsProfile' });
      } else {
        set({ state: 'error', message: errorMessage(error) });
      }
    } finally {
      busy.current.delete(mode);
    }
  }, []);

  const matchesStale = useCallback(() => {
    // The server makes new matches after a profile, tag or mode change: fetch on next view.
    loaded.current.delete('friends');
    loaded.current.delete('study');
    setMatches(IDLE);
  }, []);

  const profileSaved = useCallback(
    (saved: ProfileOut) => {
      setProfile({ state: 'ready', profile: saved });
      loaded.current.add('profile');
      matchesStale();
    },
    [matchesStale],
  );

  const value = useMemo<StudentData>(
    () => ({ profile, loadProfile, profileSaved, matchesStale, matches, loadMatches }),
    [profile, loadProfile, profileSaved, matchesStale, matches, loadMatches],
  );
  return <Context.Provider value={value}>{children}</Context.Provider>;
}

export function useStudentData(): StudentData {
  const value = useContext(Context);
  if (!value) throw new Error('useStudentData must be used inside <StudentDataProvider>');
  return value;
}
