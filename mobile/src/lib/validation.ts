// Small checks for the sign-in screen. They only help the student type the right thing:
// the backend makes the real decision (university domain allowlist, code check).

// Bangladeshi university emails usually end in .ac.bd (du.ac.bd, buet.ac.bd) or .edu /
// .edu.bd (northsouth.edu, bracu.ac.bd, iub.edu.bd).
const UNIVERSITY_SUFFIXES = ['.ac.bd', '.edu', '.edu.bd'];

const EMAIL_SHAPE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function normaliseEmail(raw: string): string {
  return raw.trim().toLowerCase();
}

export function isUniversityEmail(raw: string): boolean {
  const email = normaliseEmail(raw);
  if (!EMAIL_SHAPE.test(email)) return false;
  const domain = email.slice(email.lastIndexOf('@') + 1);
  return UNIVERSITY_SUFFIXES.some((suffix) => domain.endsWith(suffix));
}

export function isSixDigitCode(raw: string): boolean {
  return /^\d{6}$/.test(raw);
}
