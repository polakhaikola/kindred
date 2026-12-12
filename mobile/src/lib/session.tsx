// In-memory app state for the first screens: "signed in" and who you said hi to.
// Nothing is saved to the phone yet. When real sign-in lands, tokens go in
// expo-secure-store (never AsyncStorage), per CLAUDE.md.

import { createContext, useContext, useMemo, useState, type ReactNode } from 'react';

type Session = {
  email: string | null;
  signIn: (email: string) => void;
  signOut: () => void;
  saidHi: string[]; // person ids
  sayHi: (personId: string) => void;
};

const SessionContext = createContext<Session | null>(null);

export function SessionProvider({ children }: { children: ReactNode }) {
  const [email, setEmail] = useState<string | null>(null);
  const [saidHi, setSaidHi] = useState<string[]>([]);

  const value = useMemo<Session>(
    () => ({
      email,
      signIn: (e) => setEmail(e),
      signOut: () => {
        setEmail(null);
        setSaidHi([]);
      },
      saidHi,
      sayHi: (id) => setSaidHi((prev) => (prev.includes(id) ? prev : [...prev, id])),
    }),
    [email, saidHi],
  );

  return <SessionContext.Provider value={value}>{children}</SessionContext.Provider>;
}

export function useSession(): Session {
  const s = useContext(SessionContext);
  if (!s) throw new Error('useSession must be used inside <SessionProvider>');
  return s;
}
