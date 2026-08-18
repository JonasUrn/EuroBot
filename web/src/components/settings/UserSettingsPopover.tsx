'use client';

import { useCallback, useState } from 'react';
import { dataRightsApi } from '@/api';
import { LANGUAGE_REGISTRY, languageLabel, normalizeLanguage } from '@/lib';

/**
 * The one place a person exercises their data rights, on every surface.
 *
 * Before this, `/mydata` and `/deletemydata` typed into the chat box were the
 * only route — and for an anonymous widget visitor, the only route at all.
 * Nothing told anyone the commands existed, logged-in customers and staff had
 * no rights UI whatsoever, and the command replies were English/Lithuanian
 * only, so a third registered language would have answered a rights request in
 * the wrong language. Buttons remove that whole class of problem rather than
 * translating it.
 *
 * One component, three mounts, because the *behaviour* is what must not
 * diverge: the export must always carry its Art. 50(2) preamble, and the
 * erasure must always be the two-step token flow. Only the class names differ
 * by surface — the widget renders into a shadow root styled by `widget.css`
 * and cannot use the app's Tailwind utilities.
 */

export interface SettingsLanguageOptions {
  /** Codes the org has enabled. The picker renders only when there are 2+. */
  enabled: string[];
  current: string;
  onChange: (code: string) => Promise<void> | void;
}

export interface SettingsRememberOptions {
  isRemembered: boolean;
  onRemember: () => Promise<void> | void;
  onForget: () => Promise<void> | void;
}

export interface UserSettingsLabels {
  title: string;
  language: string;
  human: string;
  exportData: string;
  deleteData: string;
  remember: string;
  rememberHint: string;
  forget: string;
  remembered: string;
  deleteTitle: string;
  deleteBody: string;
  deleteConfirm: string;
  cancel: string;
  exportDone: string;
  deleteDone: string;
  error: string;
  close: string;
}

export const DEFAULT_SETTINGS_LABELS: UserSettingsLabels = {
  title: 'Settings',
  language: 'Language',
  human: 'Talk to a human',
  exportData: 'Download my data',
  deleteData: 'Delete my data',
  remember: 'Remember chats on this browser for 30 days',
  rememberHint: 'Avoid this on a shared device. You can turn it off anytime.',
  forget: 'Forget this browser',
  remembered: 'Chat history is remembered on this browser.',
  deleteTitle: 'Delete all your data?',
  deleteBody:
    'This permanently removes your messages, conversations and stored details. It cannot be undone.',
  deleteConfirm: 'Yes, delete everything',
  cancel: 'Not now',
  exportDone: 'Your data has been downloaded.',
  deleteDone: 'Your data has been deleted.',
  error: 'Something went wrong. Please try again.',
  close: 'Close settings',
};

export interface UserSettingsPopoverProps {
  /** `widget` emits `widget.css` class names; `app` emits Tailwind. */
  surface: 'widget' | 'app';
  onClose: () => void;
  labels?: Partial<UserSettingsLabels>;
  /** Customer surfaces only. Omitted on the staff profile. */
  language?: SettingsLanguageOptions;
  /**
   * Omitted when the org runs in AI-only mode, where there is nobody to
   * escalate to. The AI-disclosure strip and every control below stay visible
   * regardless — a tenant cannot switch off statutory rights.
   */
  onTalkToHuman?: () => void;
  /**
   * Widget only. This toggle is what promotes the widget token from
   * sessionStorage to localStorage, and that promotion is exactly what the
   * `chat_history_persistence` consent record authorises. Do not replicate it
   * on a surface where it would not mean that.
   */
  remember?: SettingsRememberOptions;
  /** Called after a successful erasure, once local credentials are stale. */
  onErased?: () => void;
  /** Disables the rights buttons while there is no identity to act on. */
  canUseRights?: boolean;
}

export function UserSettingsPopover({
  surface,
  onClose,
  labels,
  language,
  onTalkToHuman,
  remember,
  onErased,
  canUseRights = true,
}: UserSettingsPopoverProps) {
  const t = { ...DEFAULT_SETTINGS_LABELS, ...labels };
  const isWidget = surface === 'widget';
  const [busy, setBusy] = useState(false);
  const [confirmErasure, setConfirmErasure] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleExport = useCallback(async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const data = await dataRightsApi.export();
      // AI Act Art. 50(2): the transcript has to say which turns a machine
      // produced. Every message already carries `ai_generated`, but a person
      // opening the file should not have to infer what that key means, so the
      // download leads with a plain-language note. Added client-side because
      // it describes the file, not the stored record.
      //
      // This moved here with the button. It must not be dropped: it is the
      // thing that tells a reader which turns were machine-authored.
      const marked = {
        ai_disclosure: {
          notice:
            'Messages with "ai_generated": true were produced by an AI ' +
            'assistant, not by a human.',
          marking_method: 'metadata',
          regulation: 'EU AI Act Art. 50(2)',
        },
        ...data,
      };
      // Handed straight to the browser as a file. The export is returned
      // inline rather than stored behind a link, so there is no second copy
      // of the person's data sitting anywhere waiting to be secured.
      const blob = new Blob([JSON.stringify(marked, null, 2)], {
        type: 'application/json',
      });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `my-data-${data.generated_at.slice(0, 10)}.json`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
      URL.revokeObjectURL(url);
      setNotice(t.exportDone);
    } catch {
      setError(t.error);
    } finally {
      setBusy(false);
    }
  }, [t.error, t.exportDone]);

  const handleErasure = useCallback(async () => {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      // Two calls: the confirmation token is what stops a captured session
      // token being enough on its own to destroy someone's data.
      const { confirmation_token } = await dataRightsApi.requestErasureToken();
      await dataRightsApi.erase(confirmation_token);
      setConfirmErasure(false);
      setNotice(t.deleteDone);
      onErased?.();
    } catch {
      setError(t.error);
    } finally {
      setBusy(false);
    }
  }, [onErased, t.deleteDone, t.error]);

  const handleLanguage = useCallback(
    async (code: string) => {
      if (!language) return;
      setBusy(true);
      setError(null);
      try {
        await language.onChange(code);
      } catch {
        setError(t.error);
      } finally {
        setBusy(false);
      }
    },
    [language, t.error]
  );

  // D12: a single-language install sees no new control at all.
  const showLanguagePicker = !!language && language.enabled.length > 1;

  const rowClass = isWidget
    ? 'widget-settings-row'
    : 'flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-[13px] hover:bg-[var(--bg-sunken)] disabled:opacity-50';
  const dangerRowClass = isWidget
    ? 'widget-settings-row widget-settings-danger'
    : `${rowClass} text-[var(--clay-deep)]`;

  return (
    <div
      className={
        isWidget
          ? 'widget-settings'
          : 'flex w-[280px] flex-col gap-1 rounded-xl border border-[var(--border)] bg-[var(--bg-raised)] p-2 shadow-lg'
      }
      role="dialog"
      aria-label={t.title}
    >
      <div
        className={
          isWidget
            ? 'widget-settings-head'
            : 'flex items-center justify-between px-3 pt-1 pb-2'
        }
      >
        <span
          className={
            isWidget
              ? undefined
              : 'text-[12px] font-semibold tracking-wide text-[var(--fg-subtle)] uppercase'
          }
        >
          {t.title}
        </span>
        <button type="button" onClick={onClose} aria-label={t.close}>
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            className="h-4 w-4"
            aria-hidden="true"
          >
            <path d="M6 6l12 12M18 6 6 18" />
          </svg>
        </button>
      </div>

      {error && (
        <p className={isWidget ? 'widget-error' : 'px-3 text-[12px]'}>{error}</p>
      )}
      {notice && (
        <p className={isWidget ? 'widget-notice-banner' : 'px-3 text-[12px]'}>
          {notice}
        </p>
      )}

      {showLanguagePicker && (
        <div
          className={isWidget ? 'widget-settings-group' : 'px-3 pt-1 pb-2'}
        >
          <label
            htmlFor="settings-language"
            className={
              isWidget
                ? undefined
                : 'mb-1 block text-[12px] text-[var(--fg-subtle)]'
            }
          >
            {t.language}
          </label>
          <select
            id="settings-language"
            value={normalizeLanguage(language!.current)}
            disabled={busy}
            onChange={(event) => void handleLanguage(event.target.value)}
            className={
              isWidget
                ? undefined
                : 'w-full rounded-lg border border-[var(--border)] bg-[var(--bg)] px-2 py-1.5 text-[13px]'
            }
          >
            {language!.enabled.map((code) => (
              <option key={code} value={code}>
                {/* Named in its own language: the person choosing it is the
                    person who reads it. */}
                {LANGUAGE_REGISTRY[code] ? languageLabel(code) : code}
              </option>
            ))}
          </select>
        </div>
      )}

      {onTalkToHuman && (
        <button
          type="button"
          className={rowClass}
          onClick={() => {
            onClose();
            onTalkToHuman();
          }}
        >
          {t.human}
        </button>
      )}

      <button
        type="button"
        className={rowClass}
        onClick={() => void handleExport()}
        disabled={busy || !canUseRights}
      >
        {t.exportData}
      </button>

      <button
        type="button"
        className={dangerRowClass}
        onClick={() => setConfirmErasure(true)}
        disabled={busy || !canUseRights}
      >
        {t.deleteData}
      </button>

      {remember && (
        <div className={isWidget ? 'widget-settings-group' : 'px-3 py-2'}>
          {remember.isRemembered ? (
            <div className={isWidget ? 'widget-memory-active' : undefined}>
              <span>{t.remembered}</span>
              <button
                type="button"
                onClick={() => void remember.onForget()}
                disabled={busy}
              >
                {t.forget}
              </button>
            </div>
          ) : (
            <label>
              <input
                type="checkbox"
                checked={false}
                disabled={busy || !canUseRights}
                onChange={(event) => {
                  if (event.target.checked) void remember.onRemember();
                }}
              />
              <span>
                <strong>{t.remember}</strong>
                <small>{t.rememberHint}</small>
              </span>
            </label>
          )}
        </div>
      )}

      {confirmErasure && (
        <div
          className={
            isWidget
              ? 'widget-confirm-backdrop'
              : 'fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4'
          }
        >
          <div
            className={
              isWidget
                ? 'widget-confirm'
                : 'w-full max-w-[360px] rounded-xl border border-[var(--border)] bg-[var(--bg-raised)] p-5'
            }
            role="alertdialog"
            aria-label={t.deleteTitle}
          >
            <h3
              className={isWidget ? undefined : 'text-[14px] font-semibold'}
            >
              {t.deleteTitle}
            </h3>
            <p
              className={
                isWidget
                  ? undefined
                  : 'mt-2 text-[12.5px] leading-[1.6] text-[var(--fg-subtle)]'
              }
            >
              {t.deleteBody}
            </p>
            <div
              className={
                isWidget
                  ? 'widget-confirm-actions'
                  : 'mt-4 flex justify-end gap-2'
              }
            >
              <button
                type="button"
                onClick={() => setConfirmErasure(false)}
                disabled={busy}
              >
                {t.cancel}
              </button>
              <button
                type="button"
                className={isWidget ? 'widget-settings-danger' : undefined}
                onClick={() => void handleErasure()}
                disabled={busy}
              >
                {t.deleteConfirm}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
