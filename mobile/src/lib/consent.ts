// The privacy notice the consent screen shows (day 13). The backend accepts only notice
// versions it knows (backend/app/services/consents.py): change both together.
//
// DRAFT: the short notice below is a placeholder until the lawyer's review, and a Bangla
// version must be added before real students see it (security plan: "Privacy notice in
// Bangla and English").

export const POLICY_VERSION = '2026-12-v1-draft';

export const NOTICE_POINTS: readonly string[] = [
  'We use your university email only to confirm you are a student. It never shows on your profile.',
  'Your profile, tags and answers are used to suggest friends and study partners at your university.',
  'Kindred never asks for your location, phone number or national ID.',
  'Dating stays off unless you turn it on later, on its own screen.',
  'You can see, correct or delete your data, and withdraw consent, at any time from Profile.',
];

// The dating opt-in screen (day 16). DRAFT, like the notice above; same version.
export const DATING_POINTS: readonly string[] = [
  'Dating is off for everyone until they turn it on here. Nobody sees that you turned it on.',
  'You only see people who also turned it on.',
  'Your dating preferences are stored encrypted and separately from your profile.',
  'Turn it off any time in Profile: your dating consent is withdrawn and dating data deleted.',
];
