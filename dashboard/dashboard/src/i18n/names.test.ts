import { test } from 'node:test';
import assert from 'node:assert/strict';
import { named, regionCode, regionLabel, scopeLine } from './names.ts';

test('regionCode: a code, a Vietnamese name or an English name finds the region', () => {
  assert.equal(regionCode('Southeast'), 'Southeast');
  assert.equal(regionCode('Đông Nam Bộ'), 'Southeast');
  assert.equal(regionCode('Mekong Delta'), 'Mekong');
  assert.equal(regionCode('Miền Tây'), 'Mekong');
  assert.equal(regionCode('TP.HCM'), 'HCMC');
  assert.equal(regionCode('Ho Chi Minh City'), 'HCMC');
  assert.equal(regionCode('Miền Bắc (ngoài Hà Nội)'), 'North');
});

test('regionCode: case and surrounding spaces do not matter, an unknown name has no code', () => {
  assert.equal(regionCode('  hanoi '), 'Hanoi');
  assert.equal(regionCode('hà nội'), 'Hanoi');
  assert.equal(regionCode('Atlantis'), null);
  assert.equal(regionCode(''), null);
});

test('regionLabel: the name in the language asked, whichever form came in', () => {
  assert.equal(regionLabel('Đông Nam Bộ', 'en'), 'Southeast');
  assert.equal(regionLabel('Southeast', 'vi'), 'Đông Nam Bộ');
  assert.equal(regionLabel('HCMC', 'en'), 'Ho Chi Minh City');
  assert.equal(regionLabel('Ho Chi Minh City', 'vi'), 'TP.HCM');
  assert.equal(regionLabel('Mekong', 'vi'), 'Miền Tây');
});

test('regionLabel: an unknown name is shown as sent', () => {
  assert.equal(regionLabel('Atlantis', 'en'), 'Atlantis');
  assert.equal(regionLabel('Atlantis', 'vi'), 'Atlantis');
});

test('named: the dictionary entry <prefix>_<code>, else the fallback, else the code', () => {
  const t = { channel_TT: 'Traditional trade' };
  assert.equal(named(t, 'channel', 'TT'), 'Traditional trade');
  assert.equal(named(t, 'channel', 'XX'), 'XX');
  assert.equal(named(t, 'metric', 'sales', 'Doanh số'), 'Doanh số');
});

test('scopeLine: region and channel in the language asked, the SKU as sent, several SKUs joined', () => {
  const channel = (c: string) => named({ channel_TT: 'Traditional trade', channel_MT: 'Modern trade' }, 'channel', c);
  assert.equal(
    scopeLine({ region: 'Hà Nội', channel: 'MT', sku: 'PWD-BAG285' }, 'en', channel),
    'Hanoi · Modern trade · PWD-BAG285',
  );
  assert.equal(
    scopeLine({ region: 'Southeast', channel: 'TT', sku: null, skus: ['PWD-BAG285', 'RTD-CAN240'] }, 'vi', channel),
    'Đông Nam Bộ · Traditional trade · PWD-BAG285, RTD-CAN240',
  );
  assert.equal(scopeLine({ region: null, channel: null, sku: null }, 'en', channel), '');
});
