// A message shared from another app arrives as a deep link; send it to the "shared" screen.
import { getShareExtensionKey } from 'expo-share-intent'

export function redirectSystemPath({ path }) {
  try {
    if (path.includes(`dataUrl=${getShareExtensionKey()}`)) return '/shared'
    return path
  } catch {
    return '/'
  }
}
