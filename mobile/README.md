# Kindred mobile app

React Native + Expo (SDK 58, TypeScript, expo-router). Built with EAS in the cloud.

This first slice has **mock data only** and no backend calls:

- **Login**: university email, then a 6-digit code. No email is sent yet; any 6 digits work.
- **Today**: today's matches, groups for you, question of the day, private mood check-in.
- **Discover**: one card at a time that leads with "why you match". Photos stay hidden.
  "Say hi" or "Maybe later" (never "reject"), filter by friends or study partners.
- **Groups, Chats, Profile**: placeholders for the next slices. Profile has "Log out".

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
npm test              # small unit tests (Node's built-in test runner)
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
| `src/lib/session.tsx`   | In-memory "signed in" state. Nothing saved on the phone.          |
| `src/lib/validation.ts` | University email and code checks (and their tests).               |
| `src/theme.ts`          | Colours, spacing, font sizes from the demo.                       |

## Development build on an Android phone (day 5)

A development build is Kindred's own version of Expo Go: it has the app's native modules
and loads JavaScript from `npx expo start` on your laptop. It is built in the cloud by
EAS, so no Android Studio is needed.

One-time setup, in your own terminal (login needs your password):

```bash
npm install --global eas-cli
eas login
cd mobile
eas init        # links this app to an EAS project; writes the project ID to app.json
```

Build, then install on the phone:

```bash
eas build --platform android --profile development
```

Open the build's install link or QR code on the phone and install the APK (allow installs
from your browser if Android asks). Then run `npx expo start` on the laptop, with the
phone on the same Wi-Fi, and open Kindred on the phone.

Rebuild only when native code or `app.json` changes; JavaScript changes reload live.
Profiles are in `eas.json`: `development` (dev client, APK), `preview` (internal APK
without the dev client) and `production` (store builds, later).

## Later

- Real sign-in: tokens in `expo-secure-store`, never AsyncStorage.
- API types generated from the backend's OpenAPI schema, never hand-written.
