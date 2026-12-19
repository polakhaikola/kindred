/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { formatSeconds, secondsLeft } from './countdown.ts';

test('seconds left rounds up and stops at zero', () => {
  assert.equal(secondsLeft(10_000, 0), 10);
  assert.equal(secondsLeft(10_000, 9_001), 1);
  assert.equal(secondsLeft(10_000, 10_000), 0);
  assert.equal(secondsLeft(10_000, 20_000), 0);
});

test('formats minutes and seconds', () => {
  assert.equal(formatSeconds(75), '1:15');
  assert.equal(formatSeconds(9), '0:09');
  assert.equal(formatSeconds(0), '0:00');
  assert.equal(formatSeconds(-3), '0:00');
  assert.equal(formatSeconds(600), '10:00');
});
