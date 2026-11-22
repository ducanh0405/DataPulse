import { test } from 'node:test';
import assert from 'node:assert/strict';
import { commonEn } from '../i18n/common.en.ts';
import { commonVi } from '../i18n/common.vi.ts';
import { ClientError, errorLines } from './error.ts';

test('a request with no response shows the network message and nothing from the API', () => {
  const lines = errorLines(new ClientError('network'), commonEn);
  assert.deepEqual(lines, { summary: commonEn.errNetwork, apiMessage: null, logId: null });
});

test('an HTTP error shows its status, the API message as sent and the log ID', () => {
  const err = new ClientError('http', { status: 503, apiMessage: 'Dịch vụ tạm ngừng', logId: 'E-20261116-0003' });
  const lines = errorLines(err, commonVi);
  assert.equal(lines.summary, commonVi.errHttp.replace('{status}', '503'));
  assert.equal(lines.apiMessage, 'Dịch vụ tạm ngừng');
  assert.equal(lines.logId, 'E-20261116-0003');
});

test('not_found has its own message', () => {
  assert.equal(errorLines(new ClientError('not_found', { status: 404 }), commonEn).summary, commonEn.errNotFound);
});

test('an error that did not come from the client gets the generic message', () => {
  assert.equal(errorLines(new SyntaxError('x'), commonEn).summary, commonEn.errUnknown);
});
