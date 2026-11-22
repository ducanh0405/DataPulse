'use client';
import { useEffect, useRef, useState } from 'react';
import { useI18n } from '../i18n/provider';

/** Plays the brief's audio. A file that cannot be loaded or played says so next to the button. */
export function ListenButton({ url }: { url: string }) {
  const { t } = useI18n();
  const audio = useRef<HTMLAudioElement | null>(null);
  const [state, setState] = useState<'idle' | 'playing' | 'failed'>('idle');

  useEffect(() => () => audio.current?.pause(), []);

  const toggle = () => {
    if (state === 'playing') {
      audio.current?.pause();
      setState('idle');
      return;
    }
    const a = new Audio(url);
    audio.current = a;
    a.onended = () => setState('idle');
    a.onerror = () => setState('failed');
    a.play().then(
      () => setState('playing'),
      () => setState('failed'),
    );
  };

  return (
    <div className="listen">
      <button type="button" className="btn" onClick={toggle} aria-pressed={state === 'playing'}>
        {state === 'playing' ? t.stopListening : t.listen}
      </button>
      <span className="listen-note" role="status">
        {state === 'failed' ? t.audioUnavailable : ''}
      </span>
    </div>
  );
}
