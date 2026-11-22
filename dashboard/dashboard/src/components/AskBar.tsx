'use client';
import { useRouter } from 'next/navigation';
import { useEffect, useState, type FormEvent } from 'react';
import { useI18n } from '../i18n/provider';
import { MicIcon } from './icons';

export function AskBar() {
  const { t } = useI18n();
  const router = useRouter();
  const [micOk, setMicOk] = useState(false);

  // The browser allows the microphone only on localhost or HTTPS; checked after mount because the page is prerendered.
  useEffect(() => setMicOk(window.isSecureContext && !!navigator.mediaDevices), []);

  // No script: the form still reaches /ask/?q=... by itself.
  const submit = (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    const q = String(new FormData(e.currentTarget).get('q') ?? '').trim();
    if (q) router.push(`/ask/?q=${encodeURIComponent(q)}`);
  };

  return (
    <form className="askbar" action="/ask/" method="get" onSubmit={submit}>
      <img src="/ai-icon.svg" alt={t.aiAssistant} width={32} height={32} />
      <input name="q" type="text" required autoComplete="off" placeholder={t.askPlaceholder} aria-label={t.askPlaceholder} />
      <button
        type="button"
        className="btn"
        aria-label={t.mic}
        aria-disabled={!micOk}
        aria-describedby={micOk ? undefined : 'mic-hint'}
        title={micOk ? t.mic : t.micUnavailable}
      >
        <MicIcon />
      </button>
      {!micOk && (
        <span id="mic-hint" hidden>
          {t.micUnavailable}
        </span>
      )}
      <button type="submit" className="btn">
        {t.send}
      </button>
    </form>
  );
}
