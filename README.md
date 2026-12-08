# 🎓 AidDesk: a Tier 1 financial aid help desk (demo)

> **Unofficial demo project.** AidDesk is not affiliated with, endorsed by, or operated by DePaul
> University. It indexes **public** DePaul web pages only, holds **no student data**, and its answers
> may be out of date. Always confirm with the Office of Financial Aid.

AidDesk answers the general questions a peer financial assistant fields every day (FAFSA, deadlines,
required documents, enrollment requirements, how aid is paid out) with a source link on every answer.
It also **knows when to stop**: it hands students to Financial Aid staff when it isn't sure, and points
them to ISS, the Registrar or Student Accounts when the question belongs there.

**Stack:** React 19 + Vite + MUI · FastAPI · LangChain · FAISS · FastEmbed (bge-small) · Groq/OpenAI/Anthropic (optional)

| Answer with cited sources | Not sure → staff handoff |
|---|---|
| ![answer](docs/screenshots/answer.png) | ![handoff](docs/screenshots/handoff.png) |
| **Another office's question → referral** | **Two-in-one: answer the aid part, refer the rest** |
| ![referral](docs/screenshots/referral.png) | ![two-in-one](docs/screenshots/two_in_one.png) |
| **Account-specific + PII redaction** | **Staff escalation log** |
| ![account](docs/screenshots/account_specific.png) | ![admin](docs/screenshots/admin.png) |
| **Mobile** | |
| <img src="docs/screenshots/mobile.png" width="260"> | |

<sub>Screenshots: real index (17 public pages), Groq gpt-oss-120b, December 2026.</sub>

## Features

- **RAG over public aid pages.** `backend/sources.yaml` lists the pages. The ingester follows robots.txt, rate-limits itself, and cleans HTML and PDFs before chunking and embedding into FAISS.
- **Every answer cites its source.** Numbered citation chips in the text, plus a source list linking to the page. An answer without a valid citation is never shown.
- **Doesn't guess.** Two confidence checks:
  1. **Retrieval:** similarity score, plus whether the passages cover the question's key terms.
  2. **Generation:** the model must say it's confident and cite a passage.

  Failing either shows **Talk to Financial Aid staff** with the office's phone, email and page.
- **Referrals.** Visa, transcript and billing questions go to ISS, the Registrar or Student Accounts. Mixed questions get an answer *and* a referral.
- **Account-specific questions.** "Why was *my* grant reduced?" gets the general rule plus a staff handoff, because only staff can see records.
- **Privacy.** SSNs, 7-digit student IDs, emails, phone and card numbers are redacted on the server before the LLM or the log sees them.
- **Staff escalation log.** Handoffs, account-specific questions and thumbs-down answers go to a queue that staff review, annotate and resolve. It can be password-protected.

## Architecture

```mermaid
flowchart LR
  subgraph Frontend [React · Vite · MUI]
    UI[ChatPage / AdminPage] --> SVC[services/ axios]
  end
  SVC -- /api --> API[FastAPI]
  subgraph Backend [Python]
    API --> R[Redact PII] --> RT{Office router}
    RT -- other office --> REF[Referral]
    RT -- financial aid --> RET[FAISS + bge-small]
    RET --> G1{Gate 1: score + coverage}
    G1 -- fail --> H[Staff handoff]
    G1 -- pass --> LLM[Grounded LLM, JSON + citations]
    LLM --> GC{Grounding check: each sentence vs its passage}
    GC -- no sentence supported --> EXT[Extractive quote]
    GC -- kept / re-cited / trimmed --> G2{Gate 2: confident + cited}
    EXT --> G2
    G2 -- fail --> H
    G2 -- pass --> ANS[Answer + sources]
    H & REF & ANS --> LOG[(SQLite log)]
  end
  ING[ingest: sources.yaml → fetch → clean → chunk → embed] --> IDX[(data/index)] --> RET
```

## Project structure

```
aiddesk-web/
├── backend/                      Python API + RAG engine
│   ├── aiddesk/
│   │   ├── api.py                FastAPI routes (/api/ask, /api/feedback, /api/admin/*)
│   │   ├── pipeline.py           redact → route → retrieve → gate → generate → ground → gate
│   │   ├── grounding.py          post-generation check: sentence ↔ passage, no extra LLM calls
│   │   ├── ingest.py             fetch public pages → chunk → embed → FAISS
│   │   ├── store.py              thin FAISS store (swap for any retriever with .search)
│   │   ├── embeddings.py         FastEmbed + TF-IDF fallback (LangChain Embeddings)
│   │   ├── offices.py            office directory + referral router
│   │   ├── safety.py             PII redaction, account-specific detection
│   │   ├── llm.py                Groq / OpenAI / Anthropic via LangChain, or none
│   │   ├── escalations.py        SQLite interaction log
│   │   └── config.py             settings from env / .env
│   ├── scripts/eval.py           labelled questions for tuning thresholds
│   ├── tests/                    101 pytest tests (offline)
│   ├── sources.yaml              the public pages to index
│   └── Dockerfile
└── frontend/                     React app
    └── src/
        ├── assets/images/        logo
        ├── components/
        │   ├── layout/           Header, Footer, Sidebar
        │   ├── common/           Logo, Disclaimer, StatCard, EmptyState
        │   ├── buttons/          QuestionButton, ContactButtons
        │   ├── cards/            OfficeCard, HandoffCard, ReferralCard
        │   ├── chat/             ChatWindow, MessageBubble, AnswerContent, SourceList,
        │   │                     ChatInput, TypingIndicator, FeedbackBar, WelcomePanel
        │   ├── admin/            PasswordGate, StatsRow, EscalationTable
        │   ├── modals/           StaffNoteModal
        │   └── index.js          barrel: import { HandoffCard } from '../components'
        ├── pages/                ChatPage, AdminPage, AboutPage, NotFoundPage
        ├── layouts/MainLayout/   header + page + footer shell
        ├── routes/AppRoutes.jsx  lazy-loaded routes
        ├── services/             apiClient (axios), chatService, adminService
        ├── hooks/                useChat, useApi, useAdminAuth
        ├── constants/            routes, all UI strings
        ├── theme/                colors, MUI theme
        └── utils/                citations, date formatting
```

## Run it locally

You need Python 3.11+ and Node 20+. Use two terminals.

**Terminal 1: backend**

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
copy .env.example .env            # macOS/Linux: cp .env.example .env   (add GROQ_API_KEY for generated answers)
python -m aiddesk.ingest          # builds data/index from the public pages (~1 min, first run downloads a 130 MB model)
uvicorn aiddesk.api:app --reload --port 8000
```

**Terminal 2: frontend**

```bash
cd frontend
npm install
npm run dev                        # http://localhost:5173  (Vite proxies /api to :8000)
```

Checks:

```bash
cd backend && pytest -q                         # 101 tests, offline
cd backend && python -m scripts.eval --show-scores   # tune the confidence gate on the real index
cd frontend && npm run lint && npm run build
```

**LLM model.** With `GROQ_API_KEY` set, AidDesk uses Groq's `openai/gpt-oss-120b` at low reasoning
effort (reasoning is hidden; only the final JSON answer is parsed). Change it with `AIDDESK_GROQ_MODEL`;
`openai/gpt-oss-20b` also works and uses about the same tokens, but in our eval it added facts its
sources didn't state in 2 of 9 answers (120b: none) and rarely cited sentence by sentence.
Groq retires models: if the configured one is gone, `/api/health` returns `ok: false` with the
models your key can use, and the chat page shows that warning. On the free tier (8,000 tokens/min,
1,000 requests/day for both gpt-oss models) the eval waits 18 s between LLM calls and retries 429s, so an LLM run takes a few
minutes. If Groq fails in the live app (rate limit, outage), students get a "try again or contact
Financial Aid staff" handoff, never a raw error.

If real in-scope questions get handed off, lower `AIDDESK_MIN_SCORE_FASTEMBED` (default 0.70). If
off-topic questions get answers, raise it or raise `AIDDESK_MIN_COVERAGE` (default 0.5).

## Results

Measured on the real index (17 public pages) in December 2026. Extractive mode uses no LLM;
LLM mode uses Groq `openai/gpt-oss-120b`. A question passes if AidDesk does what a good Tier 1
assistant should: answer with a source, hand off to staff, or refer to the right office.

| Question set | Extractive | LLM (gpt-oss-120b) |
|---|---|---|
| Main set, `scripts/eval_questions.yaml` (19) | **19/19** | **19/19** |
| Holdout 1, `scripts/eval_holdout.yaml` (12, casual wording) | **11/12** | **8–9/12** |
| Holdout 2, `scripts/eval_holdout2.yaml` (12, casual wording) | **8/12** | **8–10/12** |

Read these with care:

- **The main set was used for tuning** (the 0.70 score threshold), so 19/19 shows the settings
  work on the questions they were chosen for, not that they generalise.
- **Both holdout sets have now been seen.** Holdout 1 showed that casual spellings broke the
  coverage check, which led to the casual-wording step; holdout 2 was written and run as a
  baseline (7/12 extractive) *before* that step was built, but some abbreviations in the
  spelling map (hrs, docs, max) also appear in it, so it is not fully independent. A fresh set
  of real student questions is needed before any further tuning.
- **LLM results vary by about ±1–2 questions between runs.** The model sometimes marks itself
  "not confident" on a question it answered in the previous run (same passages, temperature 0).
  The ranges above are the runs we made; a hand-off in these cases is the safe failure.
- Every LLM answer in the main set was checked by hand against the passages it cites; the
  small wording drifts that remain are listed in KNOWN_ISSUES.

## Deploy for free

| Part | Host | How |
|---|---|---|
| Backend | Render (Docker web service, free instance) | New → Web Service → this repo, root directory `backend/`, runtime Docker. Add `GROQ_API_KEY`, `AIDDESK_TRUSTED_PROXY_HOPS=3`, `ALLOWED_ORIGINS=https://<your-frontend>` and **`ADMIN_PASSWORD` (required for a public deploy: without it anyone can read the staff log and the questions in it)** as environment variables. `data/index/` is committed, so no ingest runs on the server. Health check path: `/api/health` |
| Frontend | Vercel or Netlify | Root `frontend/`, build `npm run build`, output `dist`. Set `VITE_API_URL=https://<your-service>.onrender.com`. `vercel.json` handles SPA routes |

Limits of Render's free instance (512 MB RAM, 0.1 CPU):

- **Memory fits.** Measured locally (Windows, Python 3.11): peak working set 279 MB at startup
  and flat at 254 MB after five questions, about 55% of 512 MB. Linux in the container may differ
  by some tens of MB; keep one uvicorn worker. The Dockerfile limits ONNX Runtime to 1 thread
  (`OMP_NUM_THREADS=1`, `AIDDESK_EMBED_THREADS=1`); measured with that setting: same 278 MB
  peak, Windows private memory down from 706 MB to 225 MB, answers unchanged.
- **It sleeps after 15 minutes idle, and the first request after that is slow.** Startup needs
  about 5–7 s of CPU (imports ~4 s, embedding model ~2 s, index ~1 s). At 0.1 CPU that is
  roughly 50–70 s, plus Render's own spin-up, so expect **about 1–1.5 minutes** for the first
  answer. Each later question needs ~0.1 s of CPU locally (about 1 s at 0.1 CPU) on top of the
  Groq call. The frontend pings `/api/health` on page load to start the wake-up early; if it
  hasn't answered within 3 s it shows a "Waking up the demo server" banner and keeps the send
  button disabled (typing still works) until it does. Requests time out after 150 s.
- **Per-visitor rate limit.** `/api/ask` and `/api/feedback` each allow 10 requests per minute
  per IP (`AIDDESK_RATE_LIMIT_PER_MIN`, 0 turns it off), to protect the Groq free-tier quota.
  Over the limit the API returns 429 and the chat shows a "sending messages too quickly" note.
  The IP is read from `X-Forwarded-For`, counting `AIDDESK_TRUSTED_PROXY_HOPS` entries from the
  right. **On Render this must be 3**: measured in December 2026, Render's edge always appends
  three entries (the visitor, then two of its own proxies), and anything the client sends goes in
  front of them. With the code default of 1, every visitor shared one internal Render address and
  one limit. `/api/health` → `client` shows the IP you are counted under and the entry count, so
  the setting can be re-checked after any hosting change. Entries further left come from the
  client and are ignored, so a fake header doesn't get around the limit (checked live: 10 requests
  accepted, the 11th refused, with a different fake header each time). Counts live in memory and
  reset on restart.
- **Daily LLM cap.** At most `AIDDESK_LLM_DAILY_CAP` Groq calls per UTC day (default 800, below
  the free tier's 1,000 requests/day; 0 = no cap). Only questions that pass the first confidence
  gate count. Once the cap is reached, answers switch to extractive mode (still cited and gated)
  until midnight UTC; they are logged with mode `extractive (daily cap)`, and `/api/health`
  reports that mode plus `llm_daily_cap` (`used`, `limit`, `reached`). The count is in memory,
  so a mid-day restart starts it from zero.
- **The staff log resets.** The SQLite log lives on the container's disk, which free instances
  lose on every restart, sleep and redeploy. Swap `escalations.py` for Supabase/Postgres if
  it needs to persist.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | index stats, LLM mode, whether admin is protected |
| GET | `/api/common-questions` | sidebar questions |
| POST | `/api/ask` `{question}` | answer / handoff / referral |
| POST | `/api/feedback/{id}` `{helpful}` | thumbs; a thumbs-down escalates |
| GET | `/api/admin/interactions` | stats + log (header `X-Admin-Password`) |
| PATCH | `/api/admin/interactions/{id}` `{resolved, staff_note}` | resolve an escalation |

Interactive docs: http://localhost:8000/docs

## Responsible use

- **Public pages only.** The ingester fetches only the listed URLs, honours robots.txt, identifies itself, and waits between requests.
- **No student data.** Input is redacted on the server, and the app never asks for identifiers.
- **Not affiliated with DePaul.** The disclaimer is on every screen, and the theme is a neutral teal rather than DePaul colours.
- **Office contacts.** These were checked against public pages in December 2026. Re-check them before a demo.

## Grounding check

After the LLM answers, `aiddesk/grounding.py` checks every sentence against the retrieved
passages before the answer is shown. It makes no extra LLM calls: it reuses the embedding
model already loaded for retrieval.

**How a sentence is judged.** A passage supports a sentence when one of its 1–3-line windows is
close in embedding similarity (bge-small, ≥ 0.80), the sentence shares at least 40% of its key
terms with the passage, and every number in the sentence appears in the passage. Windows of up
to 3 lines let table rows such as "Full-time hours per quarter: • 8+ • 6+ for Music" count.

**What happens to it.**

| Sentence | Result |
|---|---|
| Cited, and its cited page supports it | Kept as written |
| Cited, but only a different retrieved page supports it | The model's citation is re-pointed to that page |
| Cited, but no retrieved page supports it | Dropped |
| No citation from the model | Dropped. The prompt requires a citation on every sentence, and the check never adds one the model didn't write |
| Too short to make a claim ("Yes.", "Here's what the pages say:") | Left alone |

The supported sentences that remain are shown. Only if none remain does the question get the
extractive answer instead, and if that fails its own checks it is handed to staff. The staff
log's mode records the path: `Groq · openai/gpt-oss-120b (grounding: ok | re-cited | trimmed)`
or `extractive (grounding fallback)`. Eval results save the outcome and the model's raw reply.

**What it catches** (main eval set, gpt-oss-120b, December 2026):

- *Wrong page cited.* "Financial aid will not be disbursed until you complete the verification
  process…" was cited to Apply for Aid; only the Verification Guide says it (similarity 0.71
  vs 0.92). The citation now points to the Guide.
- *Unsupported sentence.* "DePaul packages financial aid throughout the academic year,
  disbursing the funds to your student account as they are packaged." The page says only that
  aid is packaged throughout the year (0.77–0.79). Dropped; the answer keeps "You should check
  your student account each term for any updates and any refunds that may be issued [1]."
- *Uncited claim.* "Half-time enrollment means you must be enrolled in at least half of the
  full-time credit load for your program." The pages give hour ranges, not this rule, and the
  model cited nothing. Dropped.

**Known limit: one reworded clause in an otherwise faithful sentence.** Similarity is measured
for the whole sentence, so a sentence that repeats most of its source and changes one clause
still scores high and is kept:

- "…complete it as soon as possible *to maximize aid eligibility*" (0.88). The page: filing
  early increases your *chances of receiving the maximum amount* of aid.
- "the Office of Financial Aid *requires you to update* any incorrect or changed information on
  your FAFSA *each year*" (0.86). The page: if information is wrong or changes, *inform the
  Office*.
- The half-time definition above scores 0.88 against the Complying page. It is dropped only
  because it was uncited; with a citation it would be kept.

**Other costs.**

- Dropping uncited sentences also drops correct ones the model forgot to cite. In the last run
  the verification answer lost its correct first sentence ("…the Office of Financial Aid will
  request supporting documents…").
- **Dangling reference after a dropped sentence.** A later sentence can point back to one that
  was removed: the half-time answer became "You must meet *this level* to qualify for most
  financial-aid programs…" after its first sentence (the made-up definition) was dropped.
- About 40–60 ms per answer locally (max ~170 ms), roughly 0.4–1.7 s at Render's 0.1 CPU.
  Window embeddings are precomputed in `data/index/windows.npz` (2.4 MB; rebuilt by ingest or
  `python -m aiddesk.grounding`).
- The 0.80 threshold was chosen on the December 2026 eval sentences (it keeps every correct one,
  lowest 0.83; 0.84 and up start dropping correct ones), so it is not validated on unseen
  questions.

## KNOWN_ISSUES

Found by checking every LLM answer in the eval against the passages it cites (gpt-oss-120b,
December 2026). No wrong dates, amounts or deadlines have been seen; the problems are wording
drifts and citations. Each run words answers differently, so a given drift may or may not
appear in the next run. They are noted rather than patched with more prompt rules.

- **Payout question embellishes "packaging".** The page says DePaul "packages financial aid
  throughout the academic year". Runs have added "in installments … rather than a single lump
  sum", "you can see the disbursements…" and "disbursing the funds … as they are packaged",
  none of which the page says. The grounding check now drops these (see Grounding check).
- **"Will" softened to "can".** For verification, the guide says Student Accounts *will* place
  a registration hold if you have a balance due; the answer says a hold "can be placed". The
  condition is kept, but the certainty is weakened.
- **Made-up definition of half-time.** The half-time answer adds a definition the pages don't
  give (they give hour ranges). It changes between runs: "enough credit hours to meet the
  university's minimum half-time requirement" (circular), then "at least half of the full-time
  credit load". The grounding check drops it when the model leaves it uncited (as it has so
  far), but would not catch it if it were cited (see Grounding check).
- **Intent and requirements reworded.** "Complete it as soon as possible *to maximize aid
  eligibility*" (the page: early filing improves your *chances of receiving the maximum
  amount*); "the Office *requires you to update* … your FAFSA *each year*" (the page: if
  information is wrong or changes, *inform the Office*). Not caught by the grounding check.
- **Wrong page cited.** One run cited "Apply for Aid" for a sentence from the Verification
  Guide, and "Apply for Aid" for a student-account sentence from "Financial Aid and
  Eligibility". The grounding check now re-points such citations.
- **Dangling reference after a dropped sentence (e.g. "this level").** When the grounding check
  drops a sentence, a later one can still refer to it. The half-time answer now reads "You must
  meet this level to qualify…" with no level stated. The facts shown are still supported; the
  wording is incomplete. See Grounding check, Other costs.
- **Answers take about 3 seconds.** With gpt-oss-120b, five questions through `/api/ask`
  averaged 3.1 s (slowest 3.3 s). Almost all of it is the Groq call; retrieval and both
  confidence gates take about 0.03 s. Planned fix: stream the answer to the browser (SSE) so
  text appears as it is generated.
- **Slow first answer on the free host.** The Render free instance sleeps after 15 minutes
  idle; the first question after that waits about 1–1.5 minutes while the container and the
  embedding model start (estimate, see Deploy). The staff log is also wiped on each restart.
- **Stale aid year on the Apply page.** In December 2026 the Apply for Aid page still headlines
  the 2026-27 FAFSA, so "next year's FAFSA" is answered with 2026-27 (the answer does name the year),
  and the casual "wen is the fafsa due for next yr" is handed off because the pages don't cover 2027-28.
- **LLM confidence varies between runs.** At temperature 0, the same question with the same
  passages can be answered in one run and handed off ("not confident") in the next. Holdout
  scores in LLM mode move by about ±1–2 between runs.

Remaining failure types in the holdout sets (see Results):

- **Different vocabulary, not spelling.** "If I drop a class…" gets low coverage because the
  pages say "withdraw". The casual-wording map deliberately has no synonyms.
- **Retrieval score just under the cutoff.** "my loan hasnt come thru yet" scores 0.67 (< 0.70),
  so it hands off before the coverage check.
- **Extractive mode needs one quotable sentence.** "Is there a max on how much Pell I can get"
  passes retrieval, but no single sentence (or adjacent pair) shares two key words with it, so
  extractive mode hands off; LLM mode answers it.
- **Shared topics route to the other office.** "Are refunds by direct deposit or check?" is
  referred to Student Accounts because "direct deposit" is theirs. The Refunds page itself
  sends refund questions to Student Financial Accounts, so this is arguably right.
- **"My" questions add a staff card.** "What happens if my FAFSA is selected for verification?"
  is answered with sources *and* the staff handoff card, because "my … selected" looks
  account-specific.

Fixed: an `[n]` marker the model wrote in the text but left out of its `used` list was silently
deleted, leaving that sentence uncited. Every marker in the text now counts as used. The eval
also saves each answer's raw model output (`raw_output`) for tracing.

Fixed: account-specific answers used to state facts about the student's own record ("Your Pell
Grant was reduced because…"). A prompt rule, plus a note added to questions the safety check marks
as account-specific, now keeps them general ("A Pell Grant can be reduced if…"); 6 of 6 re-checks
with gpt-oss-120b used general terms, and the staff card still handles the student's own case.

## License

MIT
