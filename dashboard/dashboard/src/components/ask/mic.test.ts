import { test } from 'node:test';
import assert from 'node:assert/strict';
import { formatElapsed, micNext } from './mic.ts';

test('the mic goes idle, recording, transcribing, idle', () => {
  const s1 = micNext('idle', 'start');
  const s2 = micNext(s1, 'stop');
  const s3 = micNext(s2, 'done');
  assert.deepEqual([s1, s2, s3], ['recording', 'transcribing', 'idle']);
});

test('a failed transcription, or a recorder error, goes back to idle', () => {
  assert.equal(micNext('transcribing', 'fail'), 'idle');
  assert.equal(micNext('recording', 'fail'), 'idle');
});

test('events that do not fit the state are ignored', () => {
  assert.equal(micNext('idle', 'stop'), 'idle');
  assert.equal(micNext('idle', 'done'), 'idle');
  assert.equal(micNext('recording', 'start'), 'recording');
  assert.equal(micNext('transcribing', 'start'), 'transcribing');
  assert.equal(micNext('transcribing', 'stop'), 'transcribing');
});

test('the recording clock reads minutes and two-digit seconds', () => {
  assert.equal(formatElapsed(0), '0:00');
  assert.equal(formatElapsed(4000), '0:04');
  assert.equal(formatElapsed(4999), '0:04');
  assert.equal(formatElapsed(75_000), '1:15');
});
