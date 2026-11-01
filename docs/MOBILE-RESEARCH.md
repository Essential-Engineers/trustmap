# TrustMap Android app: React Native research

What a native app can do that the mobile website cannot, the stack that gets an installable APK onto a phone without this machine, and the patterns borrowed from comparable apps. Design rules for the screens are in `DESIGN-RESEARCH.md`.

## 1. Stack (verified on npm, 1 Nov 2026)

| Need | Choice | Why |
|---|---|---|
| Framework | Expo SDK 58 (`expo@58.0.x`, released 29 Sep 2026) | Latest stable, more than 4 weeks old. React Native and React versions come with it via `npx expo install` |
| APK | EAS Build, `preview` profile with `android.buildType: "apk"` | Builds in Expo's cloud and gives a download link for the phone. The default `.aab` can't be installed directly. No local Android SDK or JDK needed |
| Navigation | `expo-router` (tabs: Home, Check, Report, Map) | The standard Expo navigation; a native tab bar and back gestures |
| Font | `@expo-google-fonts/anek-devanagari` | The same Anek family as the website, as static weights (React Native on Android doesn't use variable font axes) |
| Signs and pictures | `react-native-svg` | The verdict signs and scam pictures are SVG; the same drawings as the website |
| Map | Leaflet inside `react-native-webview` | No Google Maps API key. `react-native-maps` on Android needs a Google key for release builds |
| Paste and clipboard | `expo-clipboard` | Read a copied number when the app opens |
| Feel | `expo-haptics` | A strong vibration on a reported scam, a light one on verified |
| Phone and links | `Linking` (`tel:1930`, cybercrime.gov.in) | Opens the dialer and the browser |
| Storage | `@react-native-async-storage/async-storage` | Language, area, the anonymous reporter id |

Shared with the website, copied in unchanged: `i18n.js` (English and Hindi), `extract.js` (finds numbers, UPI IDs and links in a message), and the API calls. The server is the same live HTTPS server; no server change.

## 2. What native adds

1. **Share a scam message straight to TrustMap.** In the messages app, tap Share, then TrustMap, and the app opens Check with every number and link in the message already checked. This is the strongest native win: no copying, no typing.
   - ScamShield (Singapore government) built its reporting screens in React Native and centres the app on checking a pasted message, number or link.
   - Expo's own `expo-sharing` can receive shares, but that is marked experimental. `expo-share-intent` is the established third-party option. Both need a real build (EAS), not Expo Go.
2. **Clipboard check on open.** If the clipboard holds a phone number, UPI ID or link, offer "Check 98765 43210?" as one tap.
3. **Haptics** that match the verdict, so a reported scam is felt as well as seen.
4. **Native navigation:** a real tab bar, Android back button, pull to refresh on the map and alerts.
5. **Works on a weak network:** areas and language are stored on the phone; errors say "No connection" and keep what was typed.

## 3. Patterns from comparable apps

- **ScamShield:** one Check box for a number, link or message. Reporting is separate and does not replace a police report. After a report, set expectations ("under review" there; for us, "counted; shown once 3 independent people report it").
- **Chakshu / Sanchar Saathi (DoT):** report straight from the call or SMS log in seconds, 22 languages. Its flow (medium, category, details) is the same order as ours.
- **Caller ID apps:** a strong colour plus a clear action ("Do not pay", "Call 1930") at the top of the result.
- **Bank fraud-reporting apps:** a few taps, clear visual cues, and reporting kept anonymous.

## 4. Privacy (unchanged rules)

- The shared or pasted message never leaves the phone. Only the chosen identifier is sent, and the message never becomes the report's note.
- No location permission; the area is picked from the list.
- No contacts, call log or SMS permissions. Sharing is something the user starts.

## Sources
- Expo SDK 57 changelog. https://expo.dev/changelog/sdk-57
- Expo, build APKs for Android. https://docs.expo.dev/build-reference/apk/
- Expo sharing (receiving shares, experimental). https://docs.expo.dev/versions/latest/sdk/sharing/
- expo-share-intent. https://github.com/achorein/expo-share-intent
- @expo-google-fonts/anek-devanagari. https://npmjs.com/package/@expo-google-fonts/anek-devanagari
- expo-leaflet (Leaflet in a WebView). https://github.com/MetaCodeGuy/expo-leaflet
- React Native Maps with Expo (Google key needed on Android). https://reactnativerelay.com/article/react-native-maps-expo-google-maps-markers-clustering-directions
- Fighting Scams With Confidence, Part II (ScamShield, Open Government Products). https://medium.com/open-government-products/fighting-scams-with-confidence-part-ii-2703f9daff29
