/**
 * Mirror of `api/app/api/infrastructure/languages.py`.
 *
 * The backend is the authority on which languages exist — it validates every
 * write against its own registry — but the client needs the display names and
 * the `Intl` locale without a round trip, and the widget needs them before it
 * has rendered anything at all.
 *
 * Adding a language means editing both files. That is deliberate: the backend
 * registry entry is what makes the language selectable, and this entry is only
 * what makes it *readable*. A code the backend knows and this file does not
 * still works — `languageLabel` falls back to the raw code rather than
 * dropping the option — so the two can be updated in either order without a
 * broken intermediate state.
 */

export interface LanguageInfo {
  code: string;
  englishName: string;
  nativeName: string;
  intlLocale: string;
}

export const LANGUAGE_REGISTRY: Record<string, LanguageInfo> = {
  en: {
    code: 'en',
    englishName: 'English',
    nativeName: 'English',
    intlLocale: 'en-US',
  },
  lt: {
    code: 'lt',
    englishName: 'Lithuanian',
    nativeName: 'Lietuvių',
    intlLocale: 'lt-LT',
  },
};

export const DEFAULT_LANGUAGE_CODE = 'en';

export const SUPPORTED_LANGUAGE_CODES = Object.keys(LANGUAGE_REGISTRY);

/** Values written before the registry existed. Read-time only. */
const LEGACY_ALIASES: Record<string, string> = {
  english: 'en',
  lithuanian: 'lt',
};

/**
 * Coerce anything that has ever been stored in a language field to a code.
 * Mirrors `normalize_language()`: unknown input returns the fallback rather
 * than throwing, because this runs on values that came from the server.
 */
export function normalizeLanguage(
  value: string | null | undefined,
  fallback: string = DEFAULT_LANGUAGE_CODE
): string {
  if (!value) return fallback;
  const candidate = String(value).trim().toLowerCase().replace('_', '-');
  if (LANGUAGE_REGISTRY[candidate]) return candidate;
  if (LEGACY_ALIASES[candidate]) return LEGACY_ALIASES[candidate];
  const base = candidate.split('-')[0];
  if (LANGUAGE_REGISTRY[base]) return LANGUAGE_REGISTRY[base].code;
  if (LEGACY_ALIASES[base]) return LEGACY_ALIASES[base];
  return fallback;
}

/** The `Intl` locale for a language code — replaces the hand-written ternary
 * the widget used to derive one from the language name. */
export function intlLocaleFor(value: string | null | undefined): string {
  const info = LANGUAGE_REGISTRY[normalizeLanguage(value)];
  return info ? info.intlLocale : 'en-US';
}

/**
 * How a language is named in a picker: its own name, since the person reading
 * it is the person who speaks it.
 */
export function languageLabel(code: string): string {
  const info = LANGUAGE_REGISTRY[normalizeLanguage(code, code)];
  return info ? info.nativeName : code;
}

/** How a language is named in the admin UI, which is English throughout. */
export function languageAdminLabel(code: string): string {
  const info = LANGUAGE_REGISTRY[normalizeLanguage(code, code)];
  return info ? `${info.englishName} (${info.code})` : code;
}
