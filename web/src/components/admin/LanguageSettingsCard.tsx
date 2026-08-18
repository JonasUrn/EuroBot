'use client';

import { useEffect, useState } from 'react';
import { orgSettingsApi } from '@/api';
import { Button, Card, CardHeader, labelClass } from '@/components/ui';
import { SUPPORTED_LANGUAGE_CODES, languageAdminLabel } from '@/lib';

/**
 * Which languages the assistant may reply in, and which one a new conversation
 * starts in.
 *
 * The two controls live in one card and save in one request because the server
 * enforces a cross-field invariant — the default must be one of the enabled
 * languages — and checking that against a half-applied state would reject
 * legitimate edits. Turning off the language that is currently the default is
 * therefore a single operation, not two.
 *
 * Hand-rolled `useState` per field, matching the rest of this directory. There
 * is no react-hook-form, no zod and no server actions in this project.
 */
interface LanguageSettingsCardProps {
  /** Owner and admin can edit; an employee sees the same values read-only. */
  canEdit: boolean;
}

export function LanguageSettingsCard({ canEdit }: LanguageSettingsCardProps) {
  const [enabled, setEnabled] = useState<string[]>([]);
  const [defaultLanguage, setDefaultLanguage] = useState('');
  const [savedEnabled, setSavedEnabled] = useState<string[]>([]);
  const [savedDefault, setSavedDefault] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    let cancelled = false;
    orgSettingsApi
      .get()
      .then((settings) => {
        if (cancelled) return;
        setEnabled(settings.enabled_languages);
        setSavedEnabled(settings.enabled_languages);
        setDefaultLanguage(settings.default_language);
        setSavedDefault(settings.default_language);
      })
      .catch((err) => {
        if (!cancelled) {
          setError(
            err instanceof Error
              ? err.message
              : 'Language settings could not be loaded.'
          );
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const isDirty =
    defaultLanguage !== savedDefault ||
    enabled.length !== savedEnabled.length ||
    enabled.some((code, index) => code !== savedEnabled[index]);

  const toggleLanguage = (code: string) => {
    if (!canEdit) return;
    setError(null);
    setEnabled((current) => {
      if (!current.includes(code)) {
        return [...current, code];
      }
      // The last enabled language cannot be turned off: an org with no
      // language has no reply copy at all.
      if (current.length === 1) return current;
      const next = current.filter((item) => item !== code);
      // Keep the default inside the list rather than letting the server
      // reject the save. Turning off the current default promotes whatever
      // remains first.
      if (code === defaultLanguage) setDefaultLanguage(next[0]);
      return next;
    });
  };

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!isDirty) return;
    setIsSubmitting(true);
    setError(null);
    try {
      const settings = await orgSettingsApi.updateLanguages({
        default_language: defaultLanguage,
        enabled_languages: enabled,
      });
      setEnabled(settings.enabled_languages);
      setSavedEnabled(settings.enabled_languages);
      setDefaultLanguage(settings.default_language);
      setSavedDefault(settings.default_language);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'That change was not saved.'
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isLoading) return null;

  return (
    <Card>
      <CardHeader
        title="Languages"
        subtitle="Which languages the assistant answers in. Customers pick from the enabled list; a new chat starts in the default."
      />
      <form onSubmit={handleSubmit} className="flex flex-col gap-4 p-5">
        {error && (
          <p className="rounded-xl bg-[var(--clay)] px-3.5 py-3 text-[12.5px] text-[var(--clay-deep)]">
            {error}
          </p>
        )}
        <div>
          <span className={labelClass}>Enabled languages</span>
          <div className="flex flex-col gap-2">
            {SUPPORTED_LANGUAGE_CODES.map((code) => {
              const isOn = enabled.includes(code);
              const isLastOn = isOn && enabled.length === 1;
              return (
                <label
                  key={code}
                  className="flex items-center gap-2.5 rounded-xl border border-[var(--border)] px-3 py-2.5 text-[13px]"
                >
                  <input
                    type="checkbox"
                    checked={isOn}
                    disabled={!canEdit || isLastOn}
                    onChange={() => toggleLanguage(code)}
                  />
                  <span className="flex-1">{languageAdminLabel(code)}</span>
                  {isLastOn && (
                    <span className="text-[11.5px] text-[var(--fg-faint)]">
                      At least one required
                    </span>
                  )}
                </label>
              );
            })}
          </div>
        </div>
        <div>
          <label htmlFor="default-language" className={labelClass}>
            Default language
          </label>
          <select
            id="default-language"
            value={defaultLanguage}
            disabled={!canEdit}
            onChange={(event) => setDefaultLanguage(event.target.value)}
            className="w-full rounded-xl border border-[var(--border)] bg-[var(--bg)] px-3 py-2.5 text-[13px]"
          >
            {enabled.map((code) => (
              <option key={code} value={code}>
                {languageAdminLabel(code)}
              </option>
            ))}
          </select>
          <p className="mt-1.5 text-[12px] text-[var(--fg-subtle)]">
            Only enabled languages can be the default.
          </p>
        </div>
        {saved && (
          <p className="rounded-xl bg-[var(--sage)] px-3.5 py-3 text-[12.5px] text-[#41573D]">
            Saved.
          </p>
        )}
        {canEdit && (
          <div className="flex justify-end">
            <Button
              type="submit"
              isLoading={isSubmitting}
              disabled={isSubmitting || !isDirty}
            >
              Save changes
            </Button>
          </div>
        )}
      </form>
    </Card>
  );
}
