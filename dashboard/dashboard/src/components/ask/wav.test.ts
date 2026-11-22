import { test } from 'node:test';
import assert from 'node:assert/strict';
import { encodeWav } from './wav.ts';

const ascii = (v: DataView, at: number) => String.fromCharCode(...[0, 1, 2, 3].map((i) => v.getUint8(at + i)));

test('encodeWav: a 44-byte PCM header for 16 kHz mono 16-bit', () => {
  const v = new DataView(encodeWav(new Float32Array(100), 16000));
  assert.equal(ascii(v, 0), 'RIFF');
  assert.equal(v.getUint32(4, true), 36 + 200);
  assert.equal(ascii(v, 8), 'WAVE');
  assert.equal(ascii(v, 12), 'fmt ');
  assert.equal(v.getUint32(16, true), 16);
  assert.equal(v.getUint16(20, true), 1); // PCM
  assert.equal(v.getUint16(22, true), 1); // mono
  assert.equal(v.getUint32(24, true), 16000);
  assert.equal(v.getUint32(28, true), 32000); // bytes per second
  assert.equal(v.getUint16(32, true), 2); // block align
  assert.equal(v.getUint16(34, true), 16);
  assert.equal(ascii(v, 36), 'data');
  assert.equal(v.getUint32(40, true), 200);
});

test('encodeWav: the file is the header plus two bytes per sample; no samples gives a header only', () => {
  assert.equal(encodeWav(new Float32Array(100), 16000).byteLength, 44 + 200);
  assert.equal(encodeWav(new Float32Array(0), 16000).byteLength, 44);
});

test('encodeWav: samples become little-endian 16-bit integers, and values beyond 1 are clipped', () => {
  const v = new DataView(encodeWav(new Float32Array([0, 0.5, -0.5, 1, -1, 2, -2]), 16000));
  const at = (i: number) => v.getInt16(44 + 2 * i, true);
  assert.deepEqual([0, 1, 2, 3, 4, 5, 6].map(at), [0, 16383, -16384, 32767, -32768, 32767, -32768]);
});
