// Colours, spacing and type sizes, taken from the clickable demo.
// Keep every colour here so screens never hard-code hex values.

export const colors = {
  accent: '#C2410C', // "Say hi", primary buttons
  accentDark: '#9A3412',
  accentSoft: '#FFF1E8',
  accentLine: '#F6C7A8',
  teal: '#0F766E', // Kin, "why you match"
  tealDark: '#0B5F58',
  tealSoft: '#E6F2F0',
  ink: '#1F1B2E', // main text
  inkSoft: '#3B3355',
  muted: '#5B5670', // secondary text (passes 4.5:1 on white)
  line: '#DDD9E8',
  surface: '#FFFFFF',
  background: '#F6F5FB',
  chip: '#ECE9F3',
} as const;

export const space = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;

export const radius = { sm: 8, md: 14, lg: 20, pill: 999 } as const;

export const font = {
  tiny: 11, // tab labels, as in the demo
  caption: 12, // kickers, badges, tags
  small: 13,
  body: 15,
  title: 18,
  heading: 24,
  hero: 30,
} as const;

// Line heights with room for Bangla: its vowel signs sit above and below the letters, and
// Android clips glyphs that do not fit a fixed lineHeight. About 1.55x the font size;
// never set a tighter lineHeight on text that can hold Bangla (names, tags, answers).
export const leading = {
  small: 20, // font.small
  body: 24, // font.body
  title: 28, // font.title
} as const;
