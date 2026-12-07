"""Check the confidence gate and the router against labelled questions, and help tune thresholds.

    python -m scripts.eval                       # uses data/index, LLM if a key is set
    python -m scripts.eval --show-scores         # print each question's retrieval score + coverage
    python -m scripts.eval --llm none            # force extractive mode (for comparisons)
    python -m scripts.eval --file scripts/eval_holdout.yaml

Every run saves its full results (status, reason, sources, answer text) to
scripts/results/<timestamp>_<question set>_<mode>.json (gitignored), so runs can be compared.

`expect` is what a good Tier 1 assistant should do: answer, handoff, or refer:<office>.
Add questions students actually ask (taken from the escalation log) over time.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime
from pathlib import Path

import yaml
from langchain_core.callbacks import UsageMetadataCallbackHandler

from aiddesk.config import ROOT, get_settings
from aiddesk.llm import check_model
from aiddesk.pipeline import AidDesk

RESULTS_DIR = ROOT / "scripts" / "results"

# Groq free tier for openai/gpt-oss-120b and -20b (rate-limit headers, Dec 2026; same for both): 8,000 tokens/min and
# 1,000 requests/day. One question is ~1,400 tokens (1,300 prompt + ~70 out at low reasoning);
# budget ~2,400 so the 1,024-token reply cap fits too: 8,000 / 2,400 = ~3.3 calls/min, so wait
# ~18 s after each call. 429s are still retried (ask_paced) if the estimate is off.
LLM_PAUSE_S = 18.0


def mode_slug(desk: AidDesk) -> str:
    """'Groq · llama-3.1-8b-instant' -> 'groq-llama-3.1-8b-instant'; no LLM -> 'extractive'."""
    if desk.llm is None:
        return "extractive"
    return re.sub(r"[^a-z0-9.]+", "-", desk.mode.lower()).strip("-")


def results_path(question_file: Path, desk: AidDesk, now: datetime | None = None) -> Path:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M%S")
    return RESULTS_DIR / f"{stamp}_{question_file.stem}_{mode_slug(desk)}.json"


def used_llm(r) -> bool:
    """Did this question reach the generation step (and so spend LLM tokens)?"""
    return r.status == "answered" or r.handoff_reason in {"model_unsure", "llm_unavailable"}


def result_row(c: dict, got: str, hit: bool, r, hits, cov: float) -> dict:
    """One saved row. raw_output is the model's reply before any parsing, citation clean-up or
    grounding check, so a surprising answer can be traced back to what the model actually said."""
    return {
        "q": c["q"], "expect": c["expect"], "got": got, "pass": hit, "reason": r.handoff_reason,
        "score": round(hits[0].score, 4) if hits else None, "coverage": round(cov, 2),
        "citations": [{"n": x.n, "title": x.title, "url": x.url} for x in r.citations],
        "referrals": [o.key for o in r.referrals], "text": r.text, "error": r.error,
        "mode": r.mode, "grounding": r.grounding, "raw_output": r.raw_output,
    }


def ask_paced(desk, question: str, waits=(20, 40, 60, 90), sleep=time.sleep, log=print):
    """Ask, and if the LLM was rate-limited (HTTP 429), wait and retry. Uses the provider's
    Retry-After when it sent one, otherwise the next value in `waits`. Returns the last result."""
    r = desk.ask(question)
    for attempt, default_wait in enumerate(waits, 1):
        if not r.rate_limited:
            break
        wait = r.retry_after or default_wait
        log(f"      rate-limited (429); waiting {wait:.0f}s, retry {attempt}/{len(waits)}")
        sleep(wait)
        r = desk.ask(question)
    return r


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(ROOT / "scripts" / "eval_questions.yaml"))
    ap.add_argument("--show-scores", action="store_true")
    ap.add_argument("--llm", help="override AIDDESK_LLM for this run, e.g. 'none' or 'groq'")
    ap.add_argument("--pause", type=float, default=None,
                    help=f"seconds to wait after each question that used the LLM (default {LLM_PAUSE_S:.0f} "
                         "in LLM mode; see LLM_PAUSE_S)")
    args = ap.parse_args(argv)

    s = get_settings()
    if args.llm:
        s.llm_provider = args.llm
    desk = AidDesk.from_settings(s)
    if desk.llm is not None and (err := check_model(s)):
        raise SystemExit(f"Not running the eval: {err}")
    pause = args.pause if args.pause is not None else (LLM_PAUSE_S if desk.llm is not None else 0.0)
    usage = UsageMetadataCallbackHandler()  # token use, for comparing models
    if desk.llm is not None:
        desk.llm = desk.llm.with_config(callbacks=[usage])
    qfile = Path(args.file)
    cases = yaml.safe_load(qfile.read_text(encoding="utf-8"))["questions"]
    ok = 0
    rows = []
    print(f"mode={desk.mode}  min_score={desk.s.min_score}  high_score={desk.s.high_score}  "
          f"min_coverage={desk.s.min_coverage}\n")
    if pause:
        print(f"Pausing {pause:.0f}s after each LLM call; a full run takes a few minutes.\n")
    for n, c in enumerate(cases):
        r = ask_paced(desk, c["q"])
        got = f"refer:{r.referrals[0].key}" if r.status == "referred" else r.status
        hit = got == c["expect"]
        ok += hit
        hits = desk.retriever.search(r.question, desk.s.top_k)
        cov = AidDesk.coverage(r.question, hits) if hits else 0.0
        extra = f"  score={hits[0].score:.3f} cov={cov:.2f}" if args.show_scores and hits else ""
        print(f"{'PASS' if hit else 'FAIL'}  expect={c['expect']:<22} got={got:<22}{extra}  {c['q']}")
        rows.append(result_row(c, got, hit, r, hits, cov))
        if r.grounding and r.grounding["path"] != "ok":
            g = r.grounding
            print(f"      grounding: {g['path']} (dropped {len(g['dropped'])}, of which uncited "
                  f"{len(g.get('uncited', []))}; re-cited {len(g['recited'])}; of {g['checked']})")
        if r.error:
            print(f"      LLM error: {r.error[:160]}")
        if pause and used_llm(r) and n < len(cases) - 1:
            time.sleep(pause)
    print(f"\n{ok}/{len(cases)} correct")
    ms = sorted(r["grounding"]["ms"] for r in rows if r.get("grounding"))
    if ms:
        print(f"Grounding check: {len(ms)} answers, median {ms[len(ms) // 2]:.0f} ms, max {ms[-1]:.0f} ms")
    tokens = {m: {k: u[k] for k in ("input_tokens", "output_tokens", "total_tokens")}
              for m, u in usage.usage_metadata.items()}
    for m, u in tokens.items():
        print(f"Tokens ({m}): {u['input_tokens']:,} in + {u['output_tokens']:,} out = {u['total_tokens']:,}")

    out = results_path(qfile, desk)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({
        "run_at": datetime.now().isoformat(timespec="seconds"), "question_file": qfile.name,
        "mode": desk.mode, "index": getattr(desk.retriever, "meta", {}),
        "thresholds": {"min_score": desk.s.min_score, "high_score": desk.s.high_score,
                       "min_coverage": desk.s.min_coverage,
                       "grounding": desk.grounder is not None,
                       "grounding_min_support": desk.s.grounding_min_support,
                       "grounding_min_overlap": desk.s.grounding_min_overlap},
        "correct": ok, "total": len(cases), "tokens": tokens, "rows": rows,
    }, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
