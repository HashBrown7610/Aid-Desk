# AidDesk: notes for Claude Code

Portfolio demo: a Tier 1 financial aid assistant over **public** DePaul pages. It is NOT affiliated
with DePaul. Keep the disclaimer, use no DePaul branding or colours, and never add real student data.

## Layout
- `backend/`: Python 3.11+, FastAPI (`aiddesk/api.py`), RAG engine (`aiddesk/pipeline.py`).
- `frontend/`: React 19 + Vite + MUI v9, JavaScript (not TypeScript).

## Frontend conventions (keep these)
- One folder per component with an `index.jsx`: `src/components/<group>/<ComponentName>/index.jsx`.
  Groups: `layout`, `common`, `buttons`, `cards`, `chat`, `admin`, `modals`. Add new groups if needed.
- Export every component from `src/components/index.js` (barrel). Pages import from `'../../components'`.
- Pages in `src/pages/<PageName>/index.jsx`, registered in `src/routes/AppRoutes.jsx` (lazy) and `src/constants/routes.js`.
- No API calls in components. They go through `src/services/*Service.js` and are used via hooks in `src/hooks/`.
- All user-facing text lives in `src/constants/strings.js`. All colours come from `src/theme/colors.js`.
- MUI v9: use `slotProps` (not `inputProps`/`PaperProps`), and `Stack`/`Box` instead of `Grid`.
  Some icon names differ: use `MailOutlined`, `ErrorOutlined`.
- Styling uses the `sx` prop. If a component's styles get long, move them to `styles.js` next to `index.jsx`.

## Backend conventions
- The pipeline order is the product: redact → route → retrieve → gate 1 → generate → grounding
  check (`grounding.py`, drops/re-cites unsupported sentences, extractive fallback) → gate 2.
  Never let an answer through without at least one citation.
- Thresholds are in `aiddesk/config.py`. After changing them, run `python -m scripts.eval --show-scores`.
- Office contacts are in `aiddesk/offices.py`. Pages to index are in `sources.yaml` (public URLs only).
- Tests: `cd backend && pytest -q` (offline, TF-IDF fixture). Add a test for every behaviour change.

## Commands
- Backend: `cd backend && uvicorn aiddesk.api:app --reload --port 8000`
- Frontend: `cd frontend && npm run dev` (proxies `/api` to :8000)
- Checks: `pytest -q`, `npm run lint`, `npm run build`

## Status / next ideas
Done (Dec 2026; repo on GitHub at https://github.com/HashBrown7610/Aid-Desk, branch main):
- Real index from 17 live public pages (`sources.yaml` cleaned; ingest keeps accordion content and
  whole sentences; per-source `title:`). Threshold tuned to 0.70 on `scripts/eval_questions.yaml`.
- LLM: Groq `openai/gpt-oss-120b` (low reasoning, hidden), grounding prompt rules, citation clean-up,
  friendly handoff on any LLM error, `/api/health` flags a retired model. ~3.1 s per answer.
- Extractive mode can quote two adjacent sentences; casual chat spellings normalised before the
  coverage check; two-in-one questions answer the aid part and refer the rest.
- Eval: results saved to `scripts/results/` (gitignored), paced for Groq's free tier, token use
  recorded. Two holdout sets exist, but both have now been seen: don't tune on them.
- README has Results and KNOWN_ISSUES; screenshots retaken on the real index.
- Grounding check after generation (`grounding.py`): drops uncited/unsupported sentences,
  re-points wrong citations, extractive only if nothing is left. README "Grounding check".
  Answer quality is frozen: no more tuning until a fresh eval set of real questions exists.

Next, in order:
0. Pushed to GitHub (public). Ask before any push; never force-push main.
1. Deploy: backend to Render's free tier (Docker web service, root `backend/`; `GROQ_API_KEY`,
   `ADMIN_PASSWORD`, `ALLOWED_ORIGINS` as env vars; `data/index/` is committed), frontend to Vercel
   (`VITE_API_URL`). HF Docker Spaces now need a paid plan. Free Render: 512 MB RAM (we peak
   ~280 MB locally; keep 1 worker), 0.1 CPU, sleeps after 15 min idle (cold start est. 1–1.5 min),
   and the SQLite staff log is wiped on every restart/sleep/redeploy.
   Ready for it: ADMIN_PASSWORD required, ONNX at 1 thread, frontend wakes the server on load
   (banner after 3 s, 150 s timeout), 10 req/min per IP on /api/ask and /api/feedback (`ratelimit.py`,
   IP = N-th X-Forwarded-For entry from the right), daily LLM cap 800 then extractive (`usage.py`).
   Render appends 3 X-Forwarded-For entries: AIDDESK_TRUSTED_PROXY_HOPS=3 is set on Render (verified
   live Dec 8 2026 via /api/health `client`). Backend live at https://aid-desk.onrender.com.
2. Streaming answers (SSE) to hide the ~3 s LLM wait.
3. Collect real (redacted) student questions from the staff log and build a fresh, unseen eval set
   from them before any more tuning.

Other ideas: Spanish UI, persistent log (Supabase), "copy answer" button, dark mode, swapping
`FaissStore` for the DocuMind retriever (anything with `.search(q, k) -> list[Hit]`).
