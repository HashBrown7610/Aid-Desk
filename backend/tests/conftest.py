import json
from pathlib import Path

import pytest

from aiddesk.config import Settings
from aiddesk.ingest import chunk_pages
from aiddesk.embeddings import TfidfEmbeddings
from aiddesk.pipeline import AidDesk
from aiddesk.store import FaissStore

FIXTURE = Path(__file__).parent / "fixtures" / "corpus.jsonl"


@pytest.fixture(scope="session")
def store():
    pages = [json.loads(l) for l in FIXTURE.read_text().splitlines() if l.strip()]
    return FaissStore.build(chunk_pages(pages, 900, 150), TfidfEmbeddings())


@pytest.fixture
def settings(tmp_path):
    return Settings(data_dir=tmp_path, embedder="tfidf", llm_provider="none")


@pytest.fixture
def desk(store, settings):
    return AidDesk(store, None, "extractive", settings)
