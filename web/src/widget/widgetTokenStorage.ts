/**
 * Where the widget's anonymous credentials live.
 *
 * By default: `sessionStorage`. Closing the tab ends the identity, so a shared
 * or public browser does not silently re-link the next visitor to the previous
 * one's conversations (GDPR Task D1, storage hygiene).
 *
 * Once the user ticks "Remember chats" they have consented to storage that
 * outlives the session, and the credentials are *promoted* to `localStorage`.
 * That opt-in is what keeps their Art. 15/17 rights reaching more than the
 * current tab -- an export or erasure is scoped to the identity in the token,
 * so a session-only token would cap "my data" at whatever this tab has seen.
 *
 * Reads always check both stores, because a promotion or demotion can happen
 * at any point in a session and every reader has to agree on the answer.
 */

export const WIDGET_TOKEN_KEY = 'flowabot_widget_token';

export const resumeKey = (enterpriseId: string) =>
  `flowabot_widget_resume_${enterpriseId}`;

export function readStored(key: string): string | null {
  if (typeof window === 'undefined') return null;
  return sessionStorage.getItem(key) ?? localStorage.getItem(key);
}

export function writeStored(
  key: string,
  value: string,
  persist: boolean
): void {
  if (typeof window === 'undefined') return;
  if (persist) {
    localStorage.setItem(key, value);
    sessionStorage.removeItem(key);
  } else {
    sessionStorage.setItem(key, value);
    localStorage.removeItem(key);
  }
}

export function removeStored(key: string): void {
  if (typeof window === 'undefined') return;
  sessionStorage.removeItem(key);
  localStorage.removeItem(key);
}

/**
 * Move a value that already exists into the other store, keeping it intact.
 * Used when the user changes their mind about being remembered.
 */
export function moveStored(key: string, persist: boolean): void {
  const existing = readStored(key);
  if (existing === null) return;
  writeStored(key, existing, persist);
}

/**
 * Whether this browser has been opted into remembering, decided by where the
 * resume credential actually sits rather than by a separate flag that could
 * drift out of step with it.
 */
export function isRemembered(enterpriseId: string): boolean {
  if (typeof window === 'undefined') return false;
  return localStorage.getItem(resumeKey(enterpriseId)) !== null;
}
