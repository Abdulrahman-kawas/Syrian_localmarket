# Mobile app

Expo 58, React Native 0.88, React 19, TypeScript. One code base for Android, iPhone and a web build for trying it out. Folder: `mobile/`.

## Run it

```bash
cd mobile
npm ci
EXPO_PUBLIC_API_URL=http://192.168.1.20:8000/api/v1 npx expo start
```

Node 22.13 or newer. The camera, push and the keystore need a build on a phone, not the web. Without an address the app looks for the API on this computer (`10.0.2.2` from the Android emulator).

| Variable | Meaning |
|---|---|
| `EXPO_PUBLIC_API_URL` | address of the API, the only one a release needs |
| `EAS_PROJECT_ID` | printed by `eas init`; needed for push only |
| `EXPO_PUBLIC_DEV_TOOLS=1` | test builds: component gallery, pasted text in place of the camera |
| `EXPO_PUBLIC_LOOK` | test builds: compare looks |

There is no secret in the app. Everything with `EXPO_PUBLIC_` can be read by anybody who has it.

## Check it

```bash
npm run lint && npm run typecheck && npm test
npx expo-doctor
npx expo export -p web && npx expo export -p android
```

The tests read the backend's lists of kinds, notices and errors, so a value without words in both languages fails here first. The handover codes are tested against `docs/contract/vectors.json`, the same file as the backend's.

## Folders

| Folder | Holds |
|---|---|
| `src/app` | one file per screen (Expo Router) |
| `src/components` | parts used by several screens |
| `src/looks` | everything visual, one folder per look |
| `src/map` | street map, sketch, grouping |
| `src/api` | client, endpoints, types, queries |
| `src/state` | session, saved handovers, position, preferences, keystore |
| `src/lib` | logic without screens: live number, form rules, proof codes |
| `src/i18n` | Arabic and English, dates, numbers, plurals |

## Looks

Screens never name a colour, font or radius; lint refuses it. They ask `src/looks` for parts and measures. To add a look: copy a folder, change `tokens.ts` and `parts.tsx`, add one line each to `index.ts` and `parts.ts`. `CHOSEN` in `index.ts` says which one ships. `looks.test.ts` checks contrast, touch sizes and room for larger text in every look.

## Without a network

| What | How |
|---|---|
| Last offers and my appointments | kept for 7 days, shown at once on the next start with their time |
| The receiver's number and square | the key is in the phone's keystore; the phone counts on the server's clock |
| Handing over | typing and scanning are saved on the phone and sent when the network returns. The screen says that it is saved, not that it is confirmed |
| A wrong number typed offline | the server turns it into a statement of strength 1 and asks the receiver |
| Pressing one of nine numbers | needs the network, because both phones must show the same moment |

## Languages

Arabic is the first language, English the second. Both change at once, without a restart. Direction, digits (123 or ١٢٣) and theme are set in the account screen. The nine numbers, the keypad and the square never mirror. All times are Damascus time (UTC+3 all year), also on old phones that still switch to summer time.

## Push

The phone registers after the person says yes under "Appointments", and only when the server says that push is on. A tap opens what the notice is about. It needs an Expo project and a Firebase key, which belong to the owner. **Not tried on a phone yet.**

## Release

`eas.json` has three profiles: `development`, `preview` (an APK to pass around) and `production`. Set `EXPO_PUBLIC_API_URL` for each in the Expo project's environment variables, then:

```bash
npx eas-cli build -p android --profile preview
```

## Size (30 December 2026, compressed with gzip)

| Build | Raw | Compressed |
|---|---|---|
| Web, all scripts | 4.3 MB | 1.16 MB |
| Web, first screen without the map | 2.5 MB | 0.63 MB |
| Android, app code | 5.2 MB | 2.2 MB |
| Android, map engine | 2.1 MB | loaded when a map opens |
| Android, whole update with fonts and pictures | 8.3 MB | |

## Not verified here

Real phones, the camera, push, the native map web view, iPhone builds. Everything else was run in a browser against the real API.
