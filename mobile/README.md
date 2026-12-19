# Kindred mobile app

React Native + Expo (SDK 58, TypeScript, expo-router). Built with EAS in the cloud.

Sign-in is real (day 12): your university email, then the 6-digit code emailed by the
backend. The other screens still show **mock data**.

- **Login**: university email (AIUB during the pilot), then the emailed 6-digit code, with a
  resend timer and messages for offline, slow-server, wrong-code and too-many-tries cases.
  Tokens are kept in `expo-secure-store`; you stay signed in until you log out.
- **Today**: today's matches, groups for you, question of the day, private mood check-in.
- **Discover**: one card at a time that leads with "why you match". Photos stay hidden.
  "Say hi" or "Maybe later" (never "reject"), filter by friends or study partners.
- **Groups, Chats, Profile**: placeholders for the next slices. Profile has "Log out" and
  a **Server** card: it calls the backend's `/health` and shows the result, the
  environment and the host.

## Run it on your phone

You need Node.js 22.18 or newer. There are two ways to open the app:

- **Development build** (Kindred's own app, see below): `npx expo start`. This is the
  default now that `expo-dev-client` is installed, and the only way once we add native
  modules Expo Go does not include.
- **Expo Go** (quick look, no build): `npx expo start --go`, or press `s` in the running
  server to switch.

```bash
cd mobile
npm install        # first time, and after pulling new dependencies
npx expo start --go   # Expo Go; drop --go for the development build
```

- **Android**: open Expo Go and tap "Scan QR code", then scan the code in your terminal.
- **iPhone**: scan the code with the Camera app, then tap the Expo Go banner.

Your phone and computer must be on the same Wi-Fi. If the phone cannot connect (common on
university or office Wi-Fi), stop the server and run `npx expo start --tunnel` instead.

Edit any file under `src/` and save: the app reloads on the phone by itself. Shake the
phone to open the developer menu.

## Checks (CI runs these too)

```bash
npm run check         # everything below, in order
npm run lint          # ESLint (Expo rules + Prettier), fails on any warning
npm run typecheck     # TypeScript, strict + noUncheckedIndexedAccess
npm run format:check  # Prettier (npm run format fixes it)
npm run api:types:check  # generated API types match src/api/openapi.json
npm test              # unit tests (Node's built-in test runner), src/**/*.test.ts
```

Lint also blocks `console.log` (use `console.warn`/`console.error` until the scrubbed
logger arrives on day 18), `==`, and any import of AsyncStorage: tokens and personal data
go in `expo-secure-store`.

Install new packages with `npx expo install <package>`, never plain `npm install
<package>`: it picks the version that matches the Expo SDK. A package with native code
also needs a new development build.

## Where things live

| Path                    | What it is                                                        |
| ----------------------- | ----------------------------------------------------------------- |
| `src/app/`              | Screens. Every file is a route (expo-router).                     |
| `src/app/_layout.tsx`   | Root: shows login when signed out, tabs when in.                  |
| `src/app/(tabs)/`       | The five tabs: Today (`index`), Discover, Groups, Chats, Profile. |
| `src/components/`       | Shared pieces: Button, Card, Chip, Avatar.                        |
| `src/data/mock.ts`      | Made-up people and groups. Replaced by the API later.             |
| `src/lib/session.tsx`   | Who is signed in: tokens, `/me`, sign-in and sign-out.            |
| `src/api/`              | API client, generated types, token storage (see below).           |
| `src/config/`           | Which backend this build talks to.                                |
| `src/lib/validation.ts` | University email and code checks (and their tests).               |
| `src/theme.ts`          | Colours, spacing, font sizes from the demo.                       |

## Android builds (day 5, day 15)

Builds run in the cloud on EAS, so no Android Studio is needed. iOS is not built yet.

| Profile       | What you get                                            | Needs the laptop? |
| ------------- | ------------------------------------------------------- | ----------------- |
| `preview`     | A normal Kindred app talking to staging. For demos.     | No                |
| `development` | Kindred's own Expo Go: loads code from `npx expo start` | Yes, same Wi-Fi   |

One-time setup, in your own terminal (login needs your password):

```bash
npm install --global eas-cli
eas login
```

Build and install:

```bash
cd mobile
eas build --platform android --profile preview       # demo build (about 10 to 20 minutes)
eas build --platform android --profile development   # for coding with live reload
```

When a build finishes, EAS prints a link and a QR code. Open it on the phone, download
the APK and install it (allow installs from your browser if Android asks). Both
profiles use the package `com.erlichbachman.kindred`, so one replaces the other on the
phone; if Android says "App not installed", uninstall the old Kindred first and sign in
again.

Rebuild when native code or `app.json` changes (day 11 added `expo-secure-store`, so day 5
builds are out of date). JavaScript changes reach the development build live; the preview
build needs a rebuild.

**Staging sleeps** after 15 idle minutes on Render's free plan. Before a demo, open
`https://kindred-api-staging-ig8w.onrender.com/health` a minute or two early, or tap
**Check again** on the Profile tab's Server card, so the first sign-in is not slow.

## Look and Bangla (day 14)

Colours, spacing and type sizes come from the clickable demo (`src/theme.ts`): the same
hex values, the 12 to 14 point text sizes, and the bottom bar's 11 point bold labels. The
demo's Plus Jakarta Sans font is not used; the phone's system font is (see
`docs/decisions.md`).

**Bangla check.** The mock data has Bangla on purpose: a match named রুমানা, Bangla tags
(অর্ণব, আয়নাবাজি, রবীন্দ্রসংগীত), a Bangla group name and a bilingual question of the
day. On the Android phone, check that:

- **Today**: the question of the day, the "লো-ফাই আড্ডা" group and Farhana's অর্ণব tag show
  whole letters, with nothing cut off above or below the line.
- **Discover**: swipe to রুমানা; her name, the Bangla "why you match" line and her tags
  render, and the avatar shows রু.
- **Chats**: after "Say hi" to রুমানা, her name shows in the list.
- Typing Bangla in the question-of-the-day box works with a Bangla keyboard (Gboard or
  Ridmik).

Text that can hold Bangla uses `leading` line heights from the theme (about 1.55 times the
size): Android clips Bangla vowel signs under a tighter fixed `lineHeight`.

## Talking to the backend (day 11)

```ts
import { api, errorMessage } from '@/api';

const me = await api?.get('/me'); // typed from the backend's schema
await api?.post('/auth/request-code', { email }); // body checked by TypeScript too
```

`api` is `null` only when the build's settings are broken (the Server card says why).

- **Types are generated, never hand-written.** `src/api/schema.d.ts` comes from
  `src/api/openapi.json`, which the backend writes. After a backend change: in `backend/`
  run `uv run python -m app.openapi`, then here `npm run api:types`, and commit both. CI
  fails if either is stale. Name a type in `src/api/types.ts` (as an alias of the
  generated one) when a screen needs it.
- **Errors**: every failure is an `ApiError` with a `kind` (`network`, `timeout`,
  `cancelled`, `http`, `bad_response`), the HTTP `status` and the backend's `code`.
  `errorMessage(error)` turns it into a sentence for the screen.
- **Timeouts**: 15 seconds by default; pass `{ timeoutMs }` to change it, and `{ signal }`
  to cancel when a screen closes.
- **Tokens** live in `expo-secure-store` (Keychain / Keystore), never AsyncStorage. The
  client sends the access token, and on a 401 refreshes once and retries.

### Which backend a build uses

| How the app runs                      | Backend    | Set by                              |
| ------------------------------------- | ---------- | ----------------------------------- |
| `npx expo start` (dev build, Expo Go) | staging    | default; change in `.env.local`     |
| `eas build --profile development`     | staging    | `eas.json`                          |
| `eas build --profile preview`         | staging    | `eas.json`                          |
| `eas build --profile production`      | production | `eas.json` (address not chosen yet) |

To use the backend on your laptop, copy `.env.example` to `.env.local`, set
`EXPO_PUBLIC_APP_ENV=local` and `EXPO_PUBLIC_API_URL=http://<laptop Wi-Fi IP>:8000`, start
uvicorn with `--host 0.0.0.0`, and restart `npx expo start`. Plain http is allowed only
for `local`. Everything in `EXPO_PUBLIC_` variables ends up inside the app, so never put a
secret there.
