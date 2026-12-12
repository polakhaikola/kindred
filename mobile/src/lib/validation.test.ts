/// <reference types="node" />
// Run with: npm test   (uses Node's built-in test runner, no extra packages)
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { isSixDigitCode, isUniversityEmail, normaliseEmail } from './validation.ts';

test('accepts common Bangladeshi university emails', () => {
  assert.ok(isUniversityEmail('nusrat@du.ac.bd'));
  assert.ok(isUniversityEmail('nusrat@g.bracu.ac.bd'));
  assert.ok(isUniversityEmail('nusrat@northsouth.edu'));
  assert.ok(isUniversityEmail('nusrat@iub.edu.bd'));
  assert.ok(isUniversityEmail('  Nusrat@DU.AC.BD  '));
});

test('rejects personal and malformed emails', () => {
  assert.equal(isUniversityEmail('nusrat@gmail.com'), false);
  assert.equal(isUniversityEmail('nusrat@du.ac.bd.evil.com'), false);
  assert.equal(isUniversityEmail('nusrat du.ac.bd'), false);
  assert.equal(isUniversityEmail(''), false);
});

test('normalises email for sending', () => {
  assert.equal(normaliseEmail('  A@B.Ac.Bd '), 'a@b.ac.bd');
});

test('code must be exactly six digits', () => {
  assert.ok(isSixDigitCode('482913'));
  assert.equal(isSixDigitCode('48291'), false);
  assert.equal(isSixDigitCode('48291a'), false);
  assert.equal(isSixDigitCode('4829134'), false);
});
