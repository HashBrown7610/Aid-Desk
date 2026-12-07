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
- The pipeline order is the product: redact → route → retrieve → gate 1 → generate → gate 2.
  Never let an answer through without at least one citation.
- Thresholds are in `aiddesk/config.py`. After changing them, run `python -m scripts.eval --show-scores`.
- Office contacts are in `aiddesk/offices.py`. Pages to index are in `sources.yaml` (public URLs only).
- Tests: `cd backend && pytest -q` (offline, TF-IDF fixture). Add a test for every behaviour change.

## Commands
- Backend: `cd backend && uvicorn aiddesk.api:app --reload --port 8000`
- Frontend: `cd frontend && npm run dev` (proxies `/api` to :8000)
- Checks: `pytest -q`, `npm run lint`, `npm run build`

## Status / next ideas
- Not yet run against the real index (built only on a fixture). First step: `python -m aiddesk.ingest`, then eval.
- Ideas: streaming answers (SSE), Spanish UI, persistent log (Supabase), "copy answer" button,
  dark mode, swapping `FaissStore` for the DocuMind retriever (anything with `.search(q, k) -> list[Hit]`).
