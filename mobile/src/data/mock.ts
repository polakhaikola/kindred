// Mock data for the first screens. Nothing here comes from a server yet.
// These are local UI shapes, not API types: once the backend exists, API types are
// generated from FastAPI's OpenAPI schema (see CLAUDE.md), never written by hand.
// All people below are made up.

export type LookingFor = 'friends' | 'study' | 'both';

export type Person = {
  id: string;
  name: string; // first name only until both connect
  initials: string;
  tint: string; // avatar background, stands in for the blurred photo
  dept: string;
  lookingFor: LookingFor;
  matchPercent: number;
  why: string; // one-line "why you match", leads every card
  shared: { kind: string; value: string }[];
  saturday: string;
};

export type Group = {
  id: string;
  name: string;
  badge: string;
  tint: string;
  ink: string;
  when: string;
  where: string;
  spotsLeft: number;
  fit: string;
};

export const me = {
  firstName: 'Nusrat',
  initials: 'NJ',
  dept: 'CSE, 2nd year',
};

export const people: Person[] = [
  {
    id: 'tanvir',
    name: 'Tanvir',
    initials: 'TH',
    tint: '#F6C7A8',
    dept: 'CSE, 2nd year',
    lookingFor: 'study',
    matchPercent: 92,
    why: 'You both study best in pairs and would rather argue about Interstellar than compare CGPAs.',
    shared: [
      { kind: 'Course', value: 'CSE 220 · Data Structures' },
      { kind: 'Movie', value: 'Interstellar' },
      { kind: 'Music', value: 'Lo-fi study playlists' },
    ],
    saturday: 'Long walk around Dhanmondi Lake, then coffee and a problem set.',
  },
  {
    id: 'farhana',
    name: 'Farhana',
    initials: 'FA',
    tint: '#BFD8C9',
    dept: 'Architecture, 3rd year',
    lookingFor: 'friends',
    matchPercent: 88,
    why: 'Same slow-weekend energy: sketchbooks, old buildings and Arnob on repeat.',
    shared: [
      { kind: 'Weekend', value: 'Sketching around old Dhaka' },
      { kind: 'Music', value: 'Arnob' },
      { kind: 'Movie', value: 'Spirited Away' },
    ],
    saturday: 'Sketching old buildings in Puran Dhaka before it gets hot.',
  },
  {
    id: 'arif',
    name: 'Arif',
    initials: 'AR',
    tint: '#C9D3F2',
    dept: 'EEE, 1st year',
    lookingFor: 'both',
    matchPercent: 84,
    why: 'You both like small teams and early mornings, and MAT 215 is giving you both a hard time.',
    shared: [
      { kind: 'Course', value: 'MAT 215 · Linear Algebra' },
      { kind: 'Style', value: 'Small teams' },
      { kind: 'Weekend', value: 'Morning football' },
    ],
    saturday: 'Football at 7 AM, then sleeping until lunch.',
  },
  {
    id: 'sadia',
    name: 'Sadia',
    initials: 'SI',
    tint: '#F2D59B',
    dept: 'BBA, 2nd year',
    lookingFor: 'friends',
    matchPercent: 81,
    why: "You'd both defend a Bangla film to the end, and you're both free on weekend mornings.",
    shared: [
      { kind: 'Movie', value: 'Aynabaji' },
      { kind: 'Music', value: 'Coke Studio Bangla' },
      { kind: 'Free', value: 'Weekend mornings' },
    ],
    saturday: 'Trying a new fuchka place with friends.',
  },
  {
    id: 'mehedi',
    name: 'Mehedi',
    initials: 'MH',
    tint: '#D9C8F0',
    dept: 'CSE, 3rd year',
    lookingFor: 'study',
    matchPercent: 79,
    why: 'He has finished CSE 220 and likes explaining things. You like deep focus, then comparing notes.',
    shared: [
      { kind: 'Course', value: 'CSE 220 (done), CSE 221' },
      { kind: 'Music', value: 'Linkin Park' },
      { kind: 'Style', value: 'Solo, then compare notes' },
    ],
    saturday: 'Gaming until 3 AM, no regrets.',
  },
];

export const groups: Group[] = [
  {
    id: 'g1',
    name: 'CSE 220 study group',
    badge: 'CSE',
    tint: '#FFE4D3',
    ink: '#9A3412',
    when: 'Sun & Tue, 4:00 PM',
    where: 'Library, 5th floor',
    spotsLeft: 2,
    fit: "You're taking CSE 220 and like working in pairs.",
  },
  {
    id: 'g2',
    name: 'Lo-fi music meetup',
    badge: 'LOFI',
    tint: '#DCEFEC',
    ink: '#0B5F58',
    when: 'Thursday, 6:30 PM',
    where: 'Rooftop lounge',
    spotsLeft: 8,
    fit: 'Lo-fi and Bangla indie are all over your profile.',
  },
  {
    id: 'g3',
    name: 'Weekend sketch walk',
    badge: 'ART',
    tint: '#E8E2F7',
    ink: '#5B21B6',
    when: 'Saturday, 8:00 AM',
    where: 'Meet at the main gate',
    spotsLeft: 3,
    fit: 'You like slow weekends and creative things.',
  },
];

export const questionOfTheDay = "What's a small thing that made your week better?";

export const moods: { label: string; reply: string }[] = [
  { label: 'Great', reply: 'Love that. Maybe share the good energy in the question of the day?' },
  {
    label: 'Okay',
    reply: 'Okay is fine. The lo-fi meetup on Thursday is a low-effort way to unwind.',
  },
  {
    label: 'Busy',
    reply:
      'Midterm season is a lot. Your CSE 220 group meets today at 4 if a focused hour would help.',
  },
  {
    label: 'Stressed',
    reply:
      "Thanks for telling me. You're not the only one this week. Campus counselling has free, private walk-in hours, Sunday to Thursday.",
  },
  {
    label: 'Lonely',
    reply:
      "That's more common than people say, mid-semester. A small group where people are new too could help.",
  },
];

export function lookingLabel(l: LookingFor): string {
  if (l === 'friends') return 'friends';
  if (l === 'study') return 'study partners';
  return 'friends and study partners';
}
