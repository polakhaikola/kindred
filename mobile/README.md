# Kindred mobile app

React Native + Expo (SDK 58, TypeScript, expo-router). Built with EAS in the cloud later.

This first slice has **mock data only** and no backend calls:

- **Login**: university email, then a 6-digit code. No email is sent yet; any 6 digits work.
- **Today**: today's matches, groups for you, question of the day, private mood check-in.
- **Discover**: one card at a time that leads with "why you match". Photos stay hidden.
  "Say hi" or "Maybe later" (never "reject"), filter by friends or study partners.
- **Groups, Chats, Profile**: placeholders for the next slices. Profile has "Log out".

## Run it on your phone (Expo Go)

You need Node.js 22.18 or newer, and the **Expo Go** app on your phone.

```bash
cd mobile
npm install        # first time, and after pulling new dependencies
npx expo start     # starts the dev server and prints a QR code
```

- **Android**: open Expo Go and tap "Scan QR code", then scan the code in your terminal.
- **iPhone**: scan the code with the Camera app, then tap the Expo Go banner.

Your phone and computer must be on the same Wi-Fi. If the phone cannot connect (common on
university or office Wi-Fi), stop the server and run `npx expo start --tunnel` instead.

Edit any file under `src/` and save: the app reloads on the phone by itself. Shake the
phone to open the developer menu.

## Checks (CI runs these too)

```bash
npm run lint        # ESLint with Expo's config
npm run typecheck   # TypeScript
npm test            # small unit tests (Node's built-in test runner)
```

Install new packages with `npx expo install <package>`, never plain `npm install
<package>`: it picks the version that matches the Expo SDK, so the app keeps working in
Expo Go.

## Where things live

| Path                      | What it is                                          |
|---------------------------|-----------------------------------------------------|
| `src/app/`                | Screens. Every file is a route (expo-router).       |
| `src/app/_layout.tsx`     | Root: shows login when signed out, tabs when in.    |
| `src/app/(tabs)/`         | The five tabs: Today (`index`), Discover, Groups, Chats, Profile. |
| `src/components/`         | Shared pieces: Button, Card, Chip, Avatar.          |
| `src/data/mock.ts`        | Made-up people and groups. Replaced by the API later. |
| `src/lib/session.tsx`     | In-memory "signed in" state. Nothing saved on the phone. |
| `src/lib/validation.ts`   | University email and code checks (and their tests). |
| `src/theme.ts`            | Colours, spacing, font sizes from the demo.         |

## Later

- Link the Expo project to your account: `npx eas-cli@latest init` (adds the project id to
  `app.json`), then a development build with EAS.
- Real sign-in: tokens in `expo-secure-store`, never AsyncStorage.
- API types generated from the backend's OpenAPI schema, never hand-written.
