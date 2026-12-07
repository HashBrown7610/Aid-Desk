"""Fetch the public pages in sources.yaml, clean them, chunk them, and build the index.

    python -m aiddesk.ingest                 # fetch + build (fastembed)
    python -m aiddesk.ingest --embedder tfidf
    python -m aiddesk.ingest --from-corpus data/corpus.jsonl   # rebuild without re-fetching

Polite by design: honours robots.txt, identifies itself, waits between requests, and
only fetches the URLs listed in sources.yaml (no crawling).
"""
from __future__ import annotations

import argparse
import io
import json
import re
import sys
import time
import urllib.robotparser
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml
from bs4 import BeautifulSoup
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from .config import get_settings
from .embeddings import make_embedder
from .store import FaissStore

USER_AGENT = "AidDeskDemo/1.0 (unofficial student portfolio project; public pages only)"
DELAY_SECONDS = 1.5

# Page chrome that is never content
STRIP_TAGS = ["script", "style", "noscript", "nav", "header", "footer", "form", "svg", "iframe", "aside"]
STRIP_SELECTORS = [
    "[class*=breadcrumb]", "[class*=menu]", "[class*=navigation]", "[id*=nav]",
    "[class*=footer]", "[class*=skip]", "[role=navigation]", "[aria-hidden=true]",
]
INLINE_TAGS = ["a", "strong", "b", "em", "i", "u", "span", "abbr", "code", "small", "sup", "sub", "mark", "time"]


def _robots_ok(url: str, cache: dict) -> bool:
    host = urlparse(url).scheme + "://" + urlparse(url).netloc
    if host not in cache:
        rp = urllib.robotparser.RobotFileParser(host + "/robots.txt")
        try:
            rp.read()
        except Exception:
            rp = None  # unreachable robots.txt -> treat as allowed
        cache[host] = rp
    rp = cache[host]
    return True if rp is None else rp.can_fetch(USER_AGENT, url)


def _clean_text(text: str) -> str:
    text = re.sub(r"[ \t ]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def html_to_text(html: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    title = (soup.title.string or "").strip() if soup.title else ""
    title = re.sub(r"^DePaul University\s*>\s*", "", title)
    for tag in soup(STRIP_TAGS):
        tag.decompose()
    # Collapsed accordion/tab panels are aria-hidden until opened, but they are real content
    # (DePaul's contact page keeps the phone and mailing address in one). Un-hide any element
    # a disclosure button points at, and drop the buttons: their labels are screen-reader
    # text like "Collapsed <heading> accordion", and the heading is repeated in the page.
    toggles = soup.select("[aria-controls]")
    panel_ids = {i for b in toggles for i in b["aria-controls"].split()}
    for el in soup.select("[aria-hidden=true]"):
        if el.get("id") in panel_ids:
            del el["aria-hidden"]
    for b in toggles:
        if b.name == "button":
            b.decompose()
    for sel in STRIP_SELECTORS:
        for el in soup.select(sel):
            el.decompose()
    main = soup.find("main") or soup.find(id=re.compile("content", re.I)) or soup.body or soup
    h1 = main.find("h1")
    if h1 and h1.get_text(strip=True):
        title = h1.get_text(" ", strip=True)
    # get_text("\n") puts a line break around every tag, so "Go to <a>studentaid.gov</a> and
    # complete the FAFSA." became three lines. Unwrap inline tags so sentences stay whole.
    for el in main.find_all(INLINE_TAGS):
        el.unwrap()
    main.smooth()
    # keep list/table structure readable
    for li in main.find_all("li"):
        li.insert_before("\n• ")
    for tr in main.find_all("tr"):
        tr.insert_after("\n")
    text = main.get_text("\n", strip=True)
    return title, _clean_text(text)


def pdf_to_text(content: bytes) -> tuple[str, str]:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(content))
    title = (reader.metadata.title if reader.metadata and reader.metadata.title else "") or ""
    pages = [p.extract_text() or "" for p in reader.pages]
    return title, _clean_text("\n\n".join(pages))


def fetch(url: str, session: requests.Session) -> dict | None:
    r = session.get(url, timeout=30, allow_redirects=True)
    r.raise_for_status()
    final = r.url
    ctype = r.headers.get("content-type", "")
    if "pdf" in ctype or final.lower().endswith(".pdf"):
        title, text = pdf_to_text(r.content)
        title = title or Path(urlparse(final).path).stem.replace("_", " ")
    else:
        title, text = html_to_text(r.text)
    if len(text) < 200:
        print(f"  ! very little text extracted ({len(text)} chars) - check the page", file=sys.stderr)
    return {
        "url": final,
        "requested_url": url,
        "title": title or final,
        "text": text,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }


def apply_source(page: dict, src: dict) -> dict:
    """Copy per-source settings from sources.yaml onto a fetched page."""
    page["topic"] = src.get("topic", "general")
    if src.get("title"):  # e.g. PDFs served from a CDN with a hash for a file name
        page["title"] = src["title"]
    return page


def fetch_all(sources: list[dict]) -> list[dict]:
    session = requests.Session()
    session.headers["User-Agent"] = USER_AGENT
    robots: dict = {}
    pages, seen_final = [], set()
    for i, src in enumerate(sources):
        url = src["url"]
        print(f"[{i + 1}/{len(sources)}] {url}")
        if not _robots_ok(url, robots):
            print("  - skipped (robots.txt)")
            continue
        try:
            page = fetch(url, session)
        except Exception as e:  # keep going; one bad page should not kill the build
            print(f"  ! failed: {e}", file=sys.stderr)
            continue
        if page["url"] in seen_final:  # two old/new URLs redirecting to the same page
            print(f"  - duplicate of {page['url']}")
            continue
        seen_final.add(page["url"])
        apply_source(page, src)
        pages.append(page)
        print(f"  ok: {page['title'][:70]!r} ({len(page['text'])} chars)")
        time.sleep(DELAY_SECONDS)
    return pages


def chunk_pages(pages: list[dict], chunk_size: int, overlap: int) -> list[Document]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=overlap, separators=["\n\n", "\n• ", "\n", ". ", " "]
    )
    docs = []
    for p in pages:
        for j, chunk in enumerate(splitter.split_text(p["text"])):
            # Prefix the title so short chunks still carry their context into the embedding
            docs.append(Document(
                page_content=f"{p['title']}\n{chunk}",
                metadata={"url": p["url"], "title": p["title"], "topic": p.get("topic", "general"),
                          "fetched_at": p.get("fetched_at"), "chunk": j},
            ))
    return docs


def main(argv: list[str] | None = None) -> None:
    s = get_settings()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--embedder", default=s.embedder, choices=["fastembed", "tfidf"])
    ap.add_argument("--from-corpus", type=Path, help="skip fetching; rebuild from a saved corpus.jsonl")
    ap.add_argument("--out", type=Path, default=s.index_dir)
    args = ap.parse_args(argv)

    corpus_path = s.data_dir / "corpus.jsonl"
    if args.from_corpus:
        pages = [json.loads(l) for l in args.from_corpus.read_text(encoding="utf-8").splitlines() if l.strip()]
    else:
        sources = yaml.safe_load(s.sources_file.read_text())["sources"]
        pages = fetch_all(sources)
        s.data_dir.mkdir(parents=True, exist_ok=True)
        with open(corpus_path, "w", encoding="utf-8") as f:
            for p in pages:
                f.write(json.dumps(p, ensure_ascii=False) + "\n")
        print(f"\nSaved {len(pages)} pages to {corpus_path}")
    if not pages:
        sys.exit("No pages fetched - nothing to index.")

    docs = chunk_pages(pages, s.chunk_size, s.chunk_overlap)
    print(f"Embedding {len(docs)} chunks with {args.embedder}...")
    store = FaissStore.build(docs, make_embedder(args.embedder, s.fastembed_model))
    store.save(args.out)
    from .grounding import WindowIndex  # precompute grounding-check windows for the new index
    WindowIndex.build(store.docs, store.embedder).save(args.out)
    print(f"Index written to {args.out}  ({store.meta['pages']} pages, {store.meta['chunks']} chunks)")


if __name__ == "__main__":
    main()
