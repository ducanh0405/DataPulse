import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import type { Answer } from '../../api/types.ts';
import { boxMessage, buildRequest, conversationIdOf, conversationReducer, outputsOf, viewOf, type Turn } from './conversation.ts';

const fixture = (name: string) =>
  JSON.parse(readFileSync(new URL(`../../../public/mock/api/v1/answers/${name}.json`, import.meta.url), 'utf8')) as Answer;

test('each sample answer maps to its own view', () => {
  assert.equal(viewOf(fixture('answered')), 'answered');
  assert.equal(viewOf(fixture('refused')), 'refused');
  assert.equal(viewOf(fixture('insufficient_evidence')), 'evidence');
  assert.equal(viewOf(fixture('clarify')), 'clarify');
});

test('a refusal for weak evidence shows the evidence view, as the backend sends it today', () => {
  const weak = { ...fixture('refused'), refusal: { ...fixture('insufficient_evidence').refusal!, reason: 'weak_evidence' as const } };
  assert.equal(viewOf(weak), 'evidence');
});

test('a clarifying question is not shown as an ordinary answer although its status is answered', () => {
  assert.equal(fixture('clarify').status, 'answered');
  assert.equal(viewOf(fixture('clarify')), 'clarify');
});

test('the chart/table switch needs both; otherwise only the one that exists', () => {
  const a = fixture('answered');
  const table = fixture('insufficient_evidence').table;
  assert.deepEqual(outputsOf(a), ['chart']);
  assert.deepEqual(outputsOf({ ...a, chart: null, table }), ['table']);
  assert.deepEqual(outputsOf({ ...a, table }), ['chart', 'table']);
  assert.deepEqual(outputsOf({ ...a, chart: null }), []);
});

test('the box of a refusal repeats nothing the answer line already says', () => {
  for (const name of ['refused', 'insufficient_evidence']) {
    const a = fixture(name);
    assert.equal(a.refusal!.message, a.text); // the sample sends the same sentence twice
    assert.equal(boxMessage(a), null);
  }
});

test('a refusal message that differs from the answer line is still shown, and no refusal gives none', () => {
  const a = fixture('refused');
  assert.equal(boxMessage({ ...a, text: 'Short.' }), a.refusal!.message);
  assert.equal(boxMessage(fixture('answered')), null);
});

const turn = (id: number, result: Turn['result']): Turn => ({
  id,
  text: `q${id}`,
  spoken: false,
  edited: false,
  request: { text: `q${id}`, conversation_id: null },
  result,
});

test('an answer settles the turn with its id, not the last turn', () => {
  const a = fixture('answered');
  const pending = [turn(1, { kind: 'pending' }), turn(2, { kind: 'pending' })];
  const next = conversationReducer(pending, { type: 'settle', id: 1, result: { kind: 'answer', answer: a } });
  assert.deepEqual(next[0].result, { kind: 'answer', answer: a });
  assert.deepEqual(next[1].result, { kind: 'pending' });
});

test('retry sets a failed turn back to pending and keeps the others', () => {
  const failed = [turn(1, { kind: 'error', error: new Error('x') }), turn(2, { kind: 'pending' })];
  const next = conversationReducer(failed, { type: 'retry', id: 1 });
  assert.deepEqual(next[0].result, { kind: 'pending' });
  assert.equal(next.length, 2);
});

test('asking appends a turn and does not change the old list', () => {
  const before = [turn(1, { kind: 'pending' })];
  const after = conversationReducer(before, { type: 'ask', turn: turn(2, { kind: 'pending' }) });
  assert.equal(after.length, 2);
  assert.equal(before.length, 1);
});

test('the conversation id is the one of the latest answer, null before any', () => {
  const a = fixture('answered');
  const b = fixture('refused');
  assert.equal(conversationIdOf([]), null);
  assert.equal(conversationIdOf([turn(1, { kind: 'pending' })]), null);
  assert.equal(
    conversationIdOf([turn(1, { kind: 'answer', answer: a }), turn(2, { kind: 'error', error: new Error('x') })]),
    a.conversation_id,
  );
  assert.equal(
    conversationIdOf([turn(1, { kind: 'answer', answer: a }), turn(2, { kind: 'answer', answer: b })]),
    b.conversation_id,
  );
});

test('the first question carries the alert id, later ones only the conversation id', () => {
  assert.deepEqual(buildRequest({ text: 'q', turns: [], alertId: 'W-1' }), {
    text: 'q',
    conversation_id: null,
    alert_id: 'W-1',
  });
  const a = fixture('answered');
  assert.deepEqual(buildRequest({ text: 'q2', turns: [turn(1, { kind: 'answer', answer: a })], alertId: 'W-1' }), {
    text: 'q2',
    conversation_id: a.conversation_id,
  });
  assert.deepEqual(buildRequest({ text: 'q', turns: [], alertId: null }), { text: 'q', conversation_id: null });
});

test('the edited chips travel as form', () => {
  const form = fixture('answered').understood!;
  assert.deepEqual(buildRequest({ text: 'q', turns: [], alertId: null, form }).form, form);
});
