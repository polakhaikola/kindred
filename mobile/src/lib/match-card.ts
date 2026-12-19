// How a match from GET /matches is shown on a card. Pure functions, tested under Node.

import type { MatchOut, SharedTagsOut } from '../api/types';

// Soft avatar colours, standing in for the blurred photo.
const TINTS = ['#F6C7A8', '#BFD8C9', '#C9D3F2', '#F2D6E4', '#E8DFC2', '#CFE6EE'] as const;

/** Up to two initials. Works for Bangla names too (their first letter). */
export function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  const letters = words.slice(0, 2).map((w) => Array.from(w)[0] ?? '');
  return letters.join('').toUpperCase() || '?';
}

/** The same colour for the same match every time. */
export function tint(id: string): string {
  let hash = 0;
  for (const ch of id) hash = (hash * 31 + ch.charCodeAt(0)) >>> 0;
  return TINTS[hash % TINTS.length] ?? TINTS[0];
}

const ORDINALS = ['1st', '2nd', '3rd'];

/** "CSE, 2nd year", "CSE", "3rd year" or "". */
export function studyLine(department: string | null, year: number | null): string {
  const yearText = year ? `${ORDINALS[year - 1] ?? `${year}th`} year` : '';
  return [department ?? '', yearText].filter(Boolean).join(', ');
}

const PART_LABELS: Record<SharedTagsOut['part'], string> = {
  interests: 'Interests',
  taste: 'Taste',
  study_style: 'Studying',
  goals: 'Here for',
};

/** The card's "what you share" rows: a label and the shared tags as words. */
export function sharedRows(match: Pick<MatchOut, 'shared'>): { kind: string; value: string }[] {
  return match.shared.map((s) => ({
    kind: PART_LABELS[s.part],
    value: s.labels
      .map((l, i) => (i === 0 ? l.charAt(0).toUpperCase() + l.slice(1) : l))
      .join(', '),
  }));
}
