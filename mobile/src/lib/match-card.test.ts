/// <reference types="node" />
import assert from 'node:assert/strict';
import { test } from 'node:test';

import { initials, sharedRows, studyLine, tint } from './match-card.ts';

test('initials work for English and Bangla names', () => {
  assert.equal(initials('Tanvir'), 'T');
  assert.equal(initials('Nusrat Jahan'), 'NJ');
  assert.equal(initials('রুমানা'), 'র');
  assert.equal(initials('  '), '?');
});

test('the same match always gets the same colour', () => {
  assert.equal(tint('abc'), tint('abc'));
  assert.match(tint('another-id'), /^#[0-9A-F]{6}$/);
});

test('study line', () => {
  assert.equal(studyLine('CSE', 2), 'CSE, 2nd year');
  assert.equal(studyLine('EEE', 4), 'EEE, 4th year');
  assert.equal(studyLine(null, 1), '1st year');
  assert.equal(studyLine('BBA', null), 'BBA');
  assert.equal(studyLine(null, null), '');
});

test('shared rows read as words', () => {
  const rows = sharedRows({
    shared: [
      {
        part: 'interests',
        tags: ['chess', 'web-development'],
        labels: ['chess', 'web development'],
      },
      { part: 'goals', tags: ['exam-prep'], labels: ['exam prep'] },
    ],
  });
  assert.deepEqual(rows, [
    { kind: 'Interests', value: 'Chess, web development' },
    { kind: 'Here for', value: 'Exam prep' },
  ]);
});
