// Pure conversation state for the Ask screen. No React; tested in conversation.test.ts.
import type { Answer, AskRequest, Understood } from '../../api/types';

/** What the UI shows for each turn's result. */
export type TurnResult =
  | { kind: 'pending' }
  | { kind: 'answer'; answer: Answer }
  | { kind: 'error'; error: unknown };

export interface Turn {
  id: number;
  text: string;
  spoken: boolean;
  edited: boolean;
  request: AskRequest;
  result: TurnResult;
}

/** Which view the answer screen should show. */
export type AnswerView = 'answered' | 'refused' | 'evidence' | 'clarify';

/** Map an answer to its view kind. Weak evidence shows as the evidence view. */
export function viewOf(answer: Answer): AnswerView {
  if (answer.clarify && answer.clarify.ask_for.length > 0) return 'clarify';
  if (answer.refusal) {
    if (answer.status === 'insufficient_evidence' || answer.refusal.reason === 'weak_evidence') return 'evidence';
    return 'refused';
  }
  if (answer.status === 'insufficient_evidence') return 'evidence';
  return 'answered';
}

/** The message a refusal box adds under its title: the refusal's own, unless the answer line above it already says the same. */
export function boxMessage(answer: Answer): string | null {
  const m = answer.refusal?.message;
  return m && m !== answer.text ? m : null;
}

/** Which output tabs an answer has: chart, table, both, or neither. */
export function outputsOf(answer: Answer): Array<'chart' | 'table'> {
  const out: Array<'chart' | 'table'> = [];
  if (answer.chart) out.push('chart');
  if (answer.table) out.push('table');
  return out;
}

/** Immutable reducer actions. */
export type ConversationAction =
  | { type: 'ask'; turn: Turn }
  | { type: 'settle'; id: number; result: TurnResult }
  | { type: 'retry'; id: number };

/** Immutable reducer for the turn list. */
export function conversationReducer(turns: Turn[], action: ConversationAction): Turn[] {
  switch (action.type) {
    case 'ask':
      return [...turns, action.turn];
    case 'settle':
      return turns.map((t) => (t.id === action.id ? { ...t, result: action.result } : t));
    case 'retry':
      return turns.map((t) => (t.id === action.id ? { ...t, result: { kind: 'pending' } } : t));
  }
}

/** The conversation_id of the latest answer, or null before any. */
export function conversationIdOf(turns: Turn[]): string | null {
  for (let i = turns.length - 1; i >= 0; i--) {
    const r = turns[i].result;
    if (r.kind === 'answer') return r.answer.conversation_id;
  }
  return null;
}

/** Build the request body for a new question. */
export function buildRequest(opts: {
  text: string;
  turns: Turn[];
  alertId: string | null;
  form?: Understood;
}): AskRequest {
  const conversationId = conversationIdOf(opts.turns);
  const req: AskRequest = { text: opts.text, conversation_id: conversationId };
  // The first question carries the alert id; later ones only the conversation id.
  if (!conversationId && opts.alertId) req.alert_id = opts.alertId;
  if (opts.form) req.form = opts.form;
  return req;
}
