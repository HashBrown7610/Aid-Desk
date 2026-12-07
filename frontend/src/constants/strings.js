// All user-facing copy in one place, so wording changes never touch components.
const STRINGS = {
  appName: 'AidDesk',
  tagline: 'Financial aid answers, with the source every time.',
  disclaimerTitle: 'Unofficial demo',
  disclaimer:
    'AidDesk is a student portfolio project. It is not affiliated with, endorsed by, or operated by ' +
    'DePaul University. Answers come from public DePaul web pages and may be out of date. Always ' +
    'confirm with the Office of Financial Aid.',
  privacyNote: "Please don't enter personal information (SSN, student ID, account details).",
  inputPlaceholder: 'Ask about FAFSA, deadlines, documents, enrollment, disbursement…',
  welcomeTitle: 'Hi! How can I help with financial aid?',
  welcomeBody:
    "I answer general questions using DePaul's public financial aid pages and link the source. " +
    "If I'm not sure, I'll point you to a person instead of guessing.",
  commonQuestions: 'Common questions',
  sources: 'Sources',
  thinking: 'Checking the official pages…',
  handoffTitle: 'Talk to Financial Aid staff',
  handoffBody: 'They can look at your situation directly.',
  referralTitle: 'This belongs to another office',
  alsoRelevant: 'Also relevant',
  supportRequest: 'Submit a support request',
  piiRedacted:
    'I removed something that looked like personal information before processing your question.',
  feedbackPrompt: 'Was this helpful?',
  feedbackThanks: 'Thanks for the feedback!',
  feedbackEscalated: "Thanks. I've sent this to the staff log so someone can improve the answer.",
  wakingServer: 'Waking up the demo server (free hosting), this can take up to 2 minutes…',
  rateLimited: "You're sending messages too quickly. Please wait a minute and try again.",
  apiDown: "AidDesk's server isn't reachable right now. Please try again in a minute.",
  footer: 'Unofficial student project · Public pages only · No student data stored',
};

export const HANDOFF_REASONS = {
  low_retrieval: 'Not in indexed pages',
  model_unsure: 'Sources unclear',
  account_specific: 'Needs student record',
  llm_unavailable: 'AI service unavailable',
  thumbs_down: 'Marked unhelpful',
};

export default STRINGS;
