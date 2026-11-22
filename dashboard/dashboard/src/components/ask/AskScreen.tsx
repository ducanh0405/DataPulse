'use client';
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react';
import { createClient } from '../../api/client';
import type { Answer, AskRequest, Understood } from '../../api/types';
import { config } from '../../config';
import { formatNumber, formatPercent } from '../../i18n/format';
import { askEn, type AskDict } from '../../i18n/ask.en';
import { askVi } from '../../i18n/ask.vi';
import type { Common } from '../../i18n/common.en';
import { useScreen } from '../../i18n/provider';
import { Chart } from '../chart/Chart';
import { MicIcon } from '../icons';
import { DataTable } from '../table/DataTable';
import { ErrorLines } from '../ErrorLines';
import { LogIdLink } from '../LogIdLink';
import {
  boxMessage,
  buildRequest,
  conversationReducer,
  outputsOf,
  viewOf,
  type Turn,
  type TurnResult,
} from './conversation';
import { micNext, formatElapsed, type MicState } from './mic';
import { chipsOf, editUnderstood } from './understood';
import { toWav } from './wav';

/** What `useScreen(askEn, askVi)` returns as `t`: a missing key is a type error. */
type T = Common & AskDict;

let nextId = 1;

export function AskScreen() {
  const { lang, t } = useScreen(askEn, askVi);
  const [turns, dispatch] = useReducerLike(conversationReducer);
  const [alertId] = useState<string | null>(() => {
    if (typeof window === 'undefined') return null;
    return new URLSearchParams(window.location.search).get('alert_id');
  });
  const endRef = useRef<HTMLDivElement>(null);

  // Seed from ?q= on first mount.
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get('q')?.trim();
    if (q) submitQuestion(q, false);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Scroll to end after a new turn.
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
  }, [turns]);

  const submitQuestion = useCallback(
    (text: string, spoken: boolean, form?: Understood) => {
      const id = nextId++;
      const request = buildRequest({ text, turns, alertId, form });
      const turn: Turn = { id, text, spoken, edited: false, request, result: { kind: 'pending' } };
      dispatch({ type: 'ask', turn });

      const api = createClient({ baseUrl: config.apiBase, mock: config.mock });
      api.ask(request).then(
        (answer) => dispatch({ type: 'settle', id, result: { kind: 'answer', answer } }),
        (error) => dispatch({ type: 'settle', id, result: { kind: 'error', error } }),
      );
    },
    [turns, alertId, dispatch],
  );

  const retryTurn = useCallback(
    (turn: Turn) => {
      dispatch({ type: 'retry', id: turn.id });
      const api = createClient({ baseUrl: config.apiBase, mock: config.mock });
      api.ask(turn.request).then(
        (answer) => dispatch({ type: 'settle', id: turn.id, result: { kind: 'answer', answer } }),
        (error) => dispatch({ type: 'settle', id: turn.id, result: { kind: 'error', error } }),
      );
    },
    [dispatch],
  );

  return (
    <div className="page ask-page">
      <div className="ask-thread" role="log" aria-label={t.conversationTitle}>
        {turns.length === 0 && <p className="ask-empty muted">{t.emptyConversation}</p>}
        {turns.map((turn) => (
          <TurnCard key={turn.id} turn={turn} lang={lang} t={t} onRetry={() => retryTurn(turn)} onFollowUp={submitQuestion} />
        ))}
        <div ref={endRef} />
      </div>
      <AskInput t={t} lang={lang} onSubmit={submitQuestion} />
    </div>
  );
}

// ——— Turn card ———

function TurnCard({
  turn,
  lang,
  t,
  onRetry,
  onFollowUp,
}: {
  turn: Turn;
  lang: 'vi' | 'en';
  t: T;
  onRetry: () => void;
  onFollowUp: (text: string, spoken: boolean, form?: Understood) => void;
}) {
  return (
    <div className="ask-turn">
      <div className="ask-question">
        <p>{turn.text}</p>
      </div>
      {turn.result.kind === 'pending' && <p className="ask-pending muted">{t.loadingAnswer}</p>}
      {turn.result.kind === 'error' && (
        <div className="ask-error notice" role="alert">
          <p>{t.errorAnswer}</p>
          <ErrorLines error={turn.result.error} />
          <button type="button" className="btn" onClick={onRetry}>
            {t.retry}
          </button>
        </div>
      )}
      {turn.result.kind === 'answer' && (
        <AnswerCard answer={turn.result.answer} lang={lang} t={t} onFollowUp={onFollowUp} />
      )}
    </div>
  );
}

// ——— Answer card ———

function AnswerCard({
  answer,
  lang,
  t,
  onFollowUp,
}: {
  answer: Answer;
  lang: 'vi' | 'en';
  t: T;
  onFollowUp: (text: string, spoken: boolean, form?: Understood) => void;
}) {
  const view = viewOf(answer);
  const outputs = outputsOf(answer);
  const [tab, setTab] = useState<'chart' | 'table'>(outputs[0] ?? 'chart');

  return (
    <div className={`ask-answer ask-view-${view}`}>
      {/* Understood chips */}
      {answer.understood && <UnderstoodChips understood={answer.understood} t={t} onReask={onFollowUp} />}

      {/* Headline */}
      {answer.headline && (
        <div className="ask-headline">
          <span className="ask-headline-value">
            {answer.headline.unit === 'VND'
              ? formatNumber(answer.headline.value, lang)
              : `${formatNumber(answer.headline.value, lang)} ${answer.headline.unit}`}
          </span>
          <span className={answer.headline.deviation_pct < 0 ? 'dev drop' : answer.headline.deviation_pct > 0 ? 'dev rise' : 'dev'}>
            {formatPercent(answer.headline.deviation_pct, lang)} {t.answerHeadlineVs}
          </span>
        </div>
      )}

      {/* Text */}
      <p className="ask-text">{answer.text}</p>

      {answer.speech?.audio_url && <ListenAnswer url={answer.speech.audio_url} t={t} />}

      {/* Chart / Table switch */}
      {outputs.length > 1 && (
        <div className="ask-tabs" role="tablist">
          <button
            type="button"
            role="tab"
            className={tab === 'chart' ? 'btn btn-solid' : 'btn'}
            aria-selected={tab === 'chart'}
            onClick={() => setTab('chart')}
          >
            {t.chartTab}
          </button>
          <button
            type="button"
            role="tab"
            className={tab === 'table' ? 'btn btn-solid' : 'btn'}
            aria-selected={tab === 'table'}
            onClick={() => setTab('table')}
          >
            {t.tableTab}
          </button>
        </div>
      )}
      {tab === 'chart' && answer.chart && <Chart chart={answer.chart} />}
      {tab === 'table' && answer.table && (
        <DataTable
          columns={answer.table.columns}
          rows={answer.table.rows}
        />
      )}

      {/* Refusal */}
      {view === 'refused' && answer.refusal && (
        <div className="ask-refusal">
          <h3>{t.refusalTitle}</h3>
          {boxMessage(answer) && <p>{boxMessage(answer)}</p>}
          <p className="muted">
            {t.refusalReasonLabel}: {t[`reason_${answer.refusal.reason}`] ?? answer.refusal.reason}
          </p>
          {answer.refusal.suggestions.length > 0 && (
            <>
              <p className="label">{t.suggestedTopics}</p>
              <div className="ask-chips">
                {answer.refusal.suggestions.map((s) => (
                  <button key={s} type="button" className="ask-chip" onClick={() => onFollowUp(s, false)}>
                    {s}
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* Insufficient evidence */}
      {view === 'evidence' && answer.refusal && (
        <div className="ask-evidence">
          <h3>{t.insufficientTitle}</h3>
          {boxMessage(answer) && <p>{boxMessage(answer)}</p>}
          {answer.table && (
            <>
              <p className="label">{t.rawData}</p>
              <DataTable
                columns={answer.table.columns}
                rows={answer.table.rows}
              />
            </>
          )}
        </div>
      )}

      {/* Clarify */}
      {view === 'clarify' && (
        <div className="ask-clarify">
          <h3>{t.clarifyTitle}</h3>
          {answer.suggestions.length > 0 && (
            <div className="ask-chips">
              {answer.suggestions.map((s) => (
                <button key={s} type="button" className="ask-chip" onClick={() => onFollowUp(s, false)}>
                  {s}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Sources */}
      {answer.sources.length > 0 && (
        <div className="ask-sources">
          <p className="label">{t.sources}</p>
          <ul>
            {answer.sources.map((s, i) => (
              <li key={i}>
                <span className="ask-source-kind">{s.kind === 'doc' ? t.sourceDoc : t.sourceData}</span>{' '}
                <span>{s.name}</span> <span className="muted">{s.detail}</span>
              </li>
            ))}
          </ul>
          <p className="muted">
            {t.logIdLabel}: <LogIdLink id={answer.log_id} />
          </p>
        </div>
      )}

      {/* Suggestions */}
      {answer.suggestions.length > 0 && view !== 'clarify' && (
        <div className="ask-suggestions">
          <p className="label">{t.followUp}</p>
          <div className="ask-chips">
            {answer.suggestions.map((s) => (
              <button key={s} type="button" className="ask-chip" onClick={() => onFollowUp(s, false)}>
                {s}
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

// ——— Listen ———

/** Plays the answer's audio. A file that cannot be loaded or played says so next to the button. */
function ListenAnswer({ url, t }: { url: string; t: T }) {
  const audio = useRef<HTMLAudioElement | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => () => audio.current?.pause(), []);

  const play = () => {
    audio.current?.pause();
    setFailed(false);
    const a = new Audio(url);
    audio.current = a;
    a.onerror = () => setFailed(true);
    a.play().catch(() => setFailed(true));
  };

  return (
    <div className="ask-listen">
      <button type="button" className="btn" onClick={play}>
        ▶ {t.answerListenLabel}
      </button>{' '}
      <span className="muted" role="status">
        {failed ? t.listenFailed : ''}
      </span>
    </div>
  );
}

// ——— Understood chips ———

function UnderstoodChips({
  understood,
  t,
  onReask,
}: {
  understood: Understood;
  t: T;
  onReask: (text: string, spoken: boolean, form?: Understood) => void;
}) {
  const [editing, setEditing] = useState<string | null>(null);
  const [editValue, setEditValue] = useState('');
  const chips = chipsOf(understood);

  const startEdit = (field: string, current: string) => {
    setEditing(field);
    setEditValue(current);
  };

  const commitEdit = () => {
    if (editing) {
      const next = editUnderstood(understood, editing, editValue);
      if (next !== understood) {
        // Re-ask with the edited form.
        onReask(editValue, false, next);
      }
      setEditing(null);
    }
  };

  return (
    <div className="ask-understood">
      <span className="label">{t.understood}</span>
      <div className="ask-chips">
        {chips.map((chip) =>
          editing === chip.field ? (
            <form
              key={chip.field}
              className="ask-chip-edit"
              onSubmit={(e) => {
                e.preventDefault();
                commitEdit();
              }}
            >
              <input
                type="text"
                value={editValue}
                onChange={(e) => setEditValue(e.target.value)}
                autoFocus
                onBlur={commitEdit}
              />
            </form>
          ) : (
            <span key={chip.field} className={chip.changed ? 'ask-chip ask-chip-changed' : 'ask-chip'}>
              {chip.text}
              <button type="button" className="ask-chip-edit-btn" onClick={() => startEdit(chip.field, chip.text)}>
                {t.editChip}
              </button>
            </span>
          ),
        )}
      </div>
    </div>
  );
}

// ——— Ask input bar with mic ———

function AskInput({
  t,
  lang,
  onSubmit,
}: {
  t: T;
  lang: 'vi' | 'en';
  onSubmit: (text: string, spoken: boolean, form?: Understood) => void;
}) {
  const [text, setText] = useState('');
  const [mic, setMic] = useState<MicState>('idle');
  const [elapsed, setElapsed] = useState(0);
  const [micOk, setMicOk] = useState(false);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const startTimeRef = useRef(0);

  // onstop fires long after the render that started the recording; it must call the latest onSubmit (it holds the current turns).
  const onSubmitRef = useRef(onSubmit);
  useEffect(() => {
    onSubmitRef.current = onSubmit;
  }, [onSubmit]);

  useEffect(() => setMicOk(typeof window !== 'undefined' && window.isSecureContext && !!navigator.mediaDevices), []);

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const q = text.trim();
    if (q) {
      onSubmit(q, false);
      setText('');
    }
  };

  const toggleMic = async () => {
    if (mic === 'recording') {
      // Stop.
      mediaRef.current?.stop();
      setMic(micNext(mic, 'stop'));
      if (timerRef.current) clearInterval(timerRef.current);
      return;
    }
    if (mic !== 'idle') return;

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      mediaRef.current = recorder;
      const chunks: Blob[] = [];
      recorder.ondataavailable = (e) => chunks.push(e.data);
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setMic((m) => micNext(m, 'stop'));
        const blob = new Blob(chunks, { type: recorder.mimeType });
        try {
          const api = createClient({ baseUrl: config.apiBase, mock: config.mock, lang });
          const result = await api.transcribe(await toWav(blob));
          onSubmitRef.current(result.text, true);
          setMic((m) => micNext(m, 'done'));
        } catch {
          setMic((m) => micNext(m, 'fail'));
        }
      };
      recorder.onerror = () => {
        stream.getTracks().forEach((t) => t.stop());
        setMic(micNext('recording', 'fail'));
        if (timerRef.current) clearInterval(timerRef.current);
      };
      recorder.start();
      setMic(micNext(mic, 'start'));
      startTimeRef.current = Date.now();
      setElapsed(0);
      timerRef.current = setInterval(() => setElapsed(Date.now() - startTimeRef.current), 200);
    } catch {
      setMic(micNext(mic, 'fail'));
    }
  };

  return (
    <form className="ask-bar" onSubmit={handleSubmit}>
      <input
        type="text"
        value={text}
        onChange={(e) => setText(e.target.value)}
        placeholder={t.askPlaceholder}
        aria-label={t.askBarLabel}
        disabled={mic === 'recording' || mic === 'transcribing'}
      />
      {micOk && (
        <button
          type="button"
          className={`btn ask-mic ${mic !== 'idle' ? 'ask-mic-active' : ''}`}
          onClick={toggleMic}
          aria-label={mic === 'recording' ? t.stopRecording : t.micLabel}
          disabled={mic === 'transcribing'}
        >
          {mic === 'recording' && <span className="ask-elapsed">{formatElapsed(elapsed)}</span>}
          {mic === 'recording' ? '⏹' : mic === 'transcribing' ? '…' : <MicIcon />}
        </button>
      )}
      <button type="submit" className="btn btn-solid" disabled={!text.trim() || mic !== 'idle'}>
        {t.send}
      </button>
      {mic === 'recording' && <span className="ask-mic-status">{t.recording}</span>}
      {mic === 'transcribing' && <span className="ask-mic-status">{t.transcribing}</span>}
    </form>
  );
}

// ——— Minimal reducer-like hook for immutable state ———

function useReducerLike<S, A>(reducer: (state: S, action: A) => S) {
  const [state, setState] = useState<S>([] as unknown as S);
  const dispatch = useCallback(
    (action: A) => setState((prev) => reducer(prev, action)),
    [reducer],
  );
  return [state, dispatch] as const;
}
