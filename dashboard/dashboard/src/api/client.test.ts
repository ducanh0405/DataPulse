import { afterEach, test } from 'node:test';
import assert from 'node:assert/strict';
import { createClient, pickMockAnswer, questionLang } from './client.ts';

const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

/** Replaces fetch with a stub that records each URL and answers `{}`. */
function stubFetch() {
  const urls: string[] = [];
  globalThis.fetch = (async (url: string) => {
    urls.push(String(url));
    return new Response('{}', { status: 200, headers: { 'content-type': 'application/json' } });
  }) as typeof fetch;
  return urls;
}

const mock = { baseUrl: '/mock/api/v1', mock: true };

test('questionLang: Vietnamese diacritics mean vi', () => {
  assert.equal(questionLang('Doanh số miền Tây tuần này thế nào'), 'vi');
  assert.equal(questionLang('Còn mấy ngày tồn kho?'), 'vi');
});

test('questionLang: common Vietnamese words typed without diacritics mean vi', () => {
  assert.equal(questionLang('doanh so mien tay tuan nay'), 'vi');
  assert.equal(questionLang('Vi sao thi phan giam'), 'vi');
});

test('questionLang: anything else is en, a region name or a code alone included', () => {
  assert.equal(questionLang('What is the Nestlé share price today?'), 'en');
  assert.equal(questionLang('Mekong Delta sales value by channel'), 'en');
  assert.equal(questionLang('Southeast'), 'en');
  assert.equal(questionLang(''), 'en');
});

test('pickMockAnswer: English questions reach refused, insufficient evidence and clarify', () => {
  assert.equal(pickMockAnswer('What is the Nestlé share price today?'), 'refused');
  assert.equal(pickMockAnswer('Forecast next quarter sales'), 'refused');
  assert.equal(pickMockAnswer('Why did Milo value share in Mekong Delta fall in September?'), 'insufficient_evidence');
  assert.equal(pickMockAnswer('How many days of stock are left?'), 'clarify');
  assert.equal(pickMockAnswer('What are the days of cover?'), 'clarify');
});

test('pickMockAnswer: the English follow-up chips stay answered, and a share price never reads as share', () => {
  assert.equal(pickMockAnswer('Why did Mekong Delta sales value fall?'), 'answered');
  assert.equal(pickMockAnswer('Milo value share in Mekong Delta by channel'), 'answered');
  assert.equal(pickMockAnswer('Why is the share price down?'), 'refused');
});

test('pickMockAnswer: Vietnamese questions and a forced kind behave as before', () => {
  assert.equal(pickMockAnswer('Giá cổ phiếu Nestlé hôm nay bao nhiêu?'), 'refused');
  assert.equal(pickMockAnswer('Vì sao thị phần Milo miền Tây giảm?'), 'insufficient_evidence');
  assert.equal(pickMockAnswer('Doanh số miền Tây tuần này?'), 'answered');
  assert.equal(pickMockAnswer('anything', 'clarify'), 'clarify');
});

test('mock ask: the file follows the language of the question, not of the interface', async () => {
  const urls = stubFetch();
  const api = createClient({ ...mock, lang: 'vi' });
  await api.ask({ text: 'What is the Nestlé share price today?', conversation_id: null });
  await api.ask({ text: 'Giá cổ phiếu Nestlé hôm nay bao nhiêu?', conversation_id: null });
  const en = createClient({ ...mock, lang: 'en' });
  await en.ask({ text: 'Doanh số miền Tây tuần này thế nào', conversation_id: null });
  assert.deepEqual(urls, [
    '/mock/api/v1/answers/refused.en.json',
    '/mock/api/v1/answers/refused.json',
    '/mock/api/v1/answers/answered.json',
  ]);
});

test('mock alert, report and transcription: the .en file in English, the current file otherwise', async () => {
  const urls = stubFetch();
  for (const lang of ['en', 'vi'] as const) {
    const api = createClient({ ...mock, lang });
    await api.getAlert('W-20261116-0001');
    await api.createReport({ region: 'Hà Nội', week: '2026-W46' });
    await api.transcribe(new Blob(['x']));
  }
  assert.deepEqual(urls, [
    '/mock/api/v1/alerts/W-20261116-0001.en.json',
    '/mock/api/v1/report.en.json',
    '/mock/api/v1/speech/transcribe.en.json',
    '/mock/api/v1/alerts/W-20261116-0001.json',
    '/mock/api/v1/report.json',
    '/mock/api/v1/speech/transcribe.json',
  ]);
});

test('mock brief: vi and en keep their own file; quiet and data_error take .en in English', async () => {
  const urls = stubFetch();
  await createClient({ ...mock, lang: 'en', mockBrief: 'en' }).getBrief();
  await createClient({ ...mock, lang: 'vi', mockBrief: 'vi' }).getBrief();
  await createClient({ ...mock, lang: 'en', mockBrief: 'quiet' }).getBrief();
  await createClient({ ...mock, lang: 'vi', mockBrief: 'quiet' }).getBrief();
  await createClient({ ...mock, lang: 'en', mockBrief: 'data_error' }).getBrief();
  assert.deepEqual(urls, [
    '/mock/api/v1/brief.en.json',
    '/mock/api/v1/brief.vi.json',
    '/mock/api/v1/brief.quiet.en.json',
    '/mock/api/v1/brief.quiet.json',
    '/mock/api/v1/brief.data_error.en.json',
  ]);
});

test('real mode: the interface language goes on the brief, the alert and the report, not on the ask', async () => {
  const urls = stubFetch();
  for (const lang of ['en', 'vi'] as const) {
    const api = createClient({ baseUrl: '/api/v1', lang });
    await api.getBrief();
    await api.getBrief({ date: '2026-11-22', region: 'Hanoi' });
    await api.getAlert('W-20261122-0001');
    await api.createReport({ region: 'Hanoi', week: '2026-W46' });
    await api.ask({ text: 'Why?', conversation_id: null });
  }
  assert.deepEqual(urls, [
    '/api/v1/brief?lang=en',
    '/api/v1/brief?date=2026-11-22&region=Hanoi&lang=en',
    '/api/v1/alerts/W-20261122-0001?lang=en',
    '/api/v1/reports?lang=en',
    '/api/v1/ask',
    '/api/v1/brief?lang=vi',
    '/api/v1/brief?date=2026-11-22&region=Hanoi&lang=vi',
    '/api/v1/alerts/W-20261122-0001?lang=vi',
    '/api/v1/reports?lang=vi',
    '/api/v1/ask',
  ]);
});

test('real mode: the CSV and audio addresses are plain paths', () => {
  const api = createClient({ baseUrl: '/api/v1/', lang: 'en' });
  assert.equal(api.alertCsvUrl('W-1'), '/api/v1/alerts/W-1/evidence.csv');
  assert.equal(api.getSpeechUrl('A-1'), '/api/v1/speech/A-1');
});

test('real mode: the ask carries the conversation and the edited form in its JSON body', async () => {
  let sent = '';
  globalThis.fetch = (async (_url: string, init: RequestInit) => {
    sent = String(init.body);
    return new Response('{}', { status: 200 });
  }) as typeof fetch;
  const form = { metric: { key: 'sales', label: 'Sales' }, period: { from: 'a', to: 'b', label: 'c' }, compare: 'yoy', filters: { region: 'Hanoi' }, changed: ['region'] };
  await createClient({ baseUrl: '/api/v1' }).ask({ text: 'Hanoi', conversation_id: 'C-1', form });
  assert.deepEqual(JSON.parse(sent), { text: 'Hanoi', conversation_id: 'C-1', form });
});

test('real mode: the transcription is a multipart upload of speech.wav with the language', async () => {
  let body: FormData | undefined;
  globalThis.fetch = (async (_url: string, init: RequestInit) => {
    body = init.body as FormData;
    return new Response('{}', { status: 200 });
  }) as typeof fetch;
  await createClient({ baseUrl: '/api/v1', lang: 'en' }).transcribe(new Blob(['x'], { type: 'audio/wav' }));
  const audio = body!.get('audio') as File;
  assert.equal(audio.name, 'speech.wav');
  assert.equal(audio.type, 'audio/wav');
  assert.equal(body!.get('lang'), 'en');
});

function failWith(status: number, body: string) {
  globalThis.fetch = (async () => new Response(body, { status })) as typeof fetch;
}

test('real mode: an error body becomes a ClientError with its status and message', async () => {
  const api = createClient({ baseUrl: '/api/v1' });
  failWith(404, JSON.stringify({ error: { code: 'not_found', message: 'No alert W-9.' } }));
  await assert.rejects(api.getAlert('W-9'), { code: 'not_found', status: 404, apiMessage: 'No alert W-9.', logId: null });
  failWith(503, JSON.stringify({ error: { code: 'service_unavailable', message: 'Model is down.', log_id: 'E-20261122-0001' } }));
  await assert.rejects(api.getBrief(), { code: 'http', status: 503, apiMessage: 'Model is down.', logId: 'E-20261122-0001' });
  failWith(500, 'not json');
  await assert.rejects(api.getBrief(), { code: 'http', status: 500, apiMessage: null });
});
