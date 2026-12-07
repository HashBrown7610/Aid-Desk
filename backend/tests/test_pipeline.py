from langchain_core.language_models.fake_chat_models import FakeListChatModel

import json

import pytest
from langchain_core.documents import Document
from langchain_core.messages import AIMessage
from langchain_core.runnables import RunnableLambda

from aiddesk.config import Settings
from aiddesk.embeddings import TfidfEmbeddings
from aiddesk.escalations import Log
from pathlib import Path
from aiddesk.ingest import apply_source, chunk_pages, html_to_text
from aiddesk.offices import route
from aiddesk.pipeline import AidDesk, _tokens, normalize_chat, normalize_citations, tidy_citations
from aiddesk.safety import is_account_specific, redact
from aiddesk.store import FaissStore, Hit

from .conftest import FIXTURE


# ---------- answering + citations -------------------------------------------------
def test_answers_in_scope_question_with_citation(desk):
    r = desk.ask("What is DePaul's FAFSA school code?")
    assert r.status == "answered"
    assert "001671" in r.text
    assert r.citations and r.citations[0].url.startswith("https://www.depaul.edu/")
    assert "[1]" in r.text


def test_every_answer_has_a_source(desk):
    for q in ["How many credit hours is full-time for graduate students?",
              "How often are refunds processed?",
              "What happens if my FAFSA is selected for verification?"]:
        r = desk.ask(q)
        assert r.status == "answered", q
        assert r.citations, q


# ---------- confidence gate ------------------------------------------------------
def test_out_of_scope_hands_off_instead_of_guessing(desk):
    r = desk.ask("What is the parking permit price at the Lincoln Park garage?")
    assert r.status == "handoff"
    assert r.handoff_reason == "low_retrieval"
    assert r.show_handoff and "contact-us" in r.handoff_office.url
    assert not r.citations


def test_llm_unsure_hands_off(store, settings):
    llm = FakeListChatModel(responses=['{"answer": "", "confident": false, "used": []}'])
    d = AidDesk(store, llm, "fake", settings)
    r = d.ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "handoff" and r.handoff_reason == "model_unsure"


def test_llm_answer_is_renumbered_to_distinct_pages(store, settings):
    llm = FakeListChatModel(responses=[
        '```json\n{"answer": "It opens October 1, 2026 [1]. File early [1, 3].", "confident": true, "used": [1, 3]}\n```'])
    d = AidDesk(store, llm, "fake", settings)
    r = d.ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "answered"
    assert [c.n for c in r.citations] == list(range(1, len(r.citations) + 1))
    assert "[1]" in r.text


def test_llm_garbage_output_hands_off(store, settings):
    d = AidDesk(store, FakeListChatModel(responses=["Sure! The deadline is whenever."]), "fake", settings)
    assert d.ask("When can I submit the FAFSA for 2027-28?").status == "handoff"


def test_only_the_final_answer_is_parsed_never_reasoning(store, settings):
    # A model that inlines its reasoning, with JSON-looking text inside it.
    llm = FakeListChatModel(responses=[
        '<think>Draft: {"answer": "It opens in March [2].", "confident": true, "used": [2]}</think>'
        '{"answer": "It opens October 1, 2026 [1].", "confident": true, "used": [1]}'])
    r = AidDesk(store, llm, "fake", settings).ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "answered" and "October 1, 2026" in r.text and "March" not in r.text


def test_unfinished_reasoning_is_not_parsed_as_an_answer(store, settings):
    llm = FakeListChatModel(responses=['<think>{"answer": "Maybe March [1]", "confident": true, "used": [1]}'])
    r = AidDesk(store, llm, "fake", settings).ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "handoff" and r.handoff_reason == "model_unsure"


@pytest.mark.parametrize("raw, expected", [
    ("Code is 001671【1】.", "Code is 001671[1]."),
    ("Code is 001671 【1†L3-L5】.", "Code is 001671 [1]."),
    ("Full-time is 12 hours ［1, 3］.", "Full-time is 12 hours [1, 3]."),
    ("Weekly 〔2〕.", "Weekly [2]."),
    ("Weekly [2†source].", "Weekly [2]."),
    ("Unchanged [1].", "Unchanged [1]."),
])
def test_normalize_citations_handles_other_bracket_styles(raw, expected):
    assert normalize_citations(raw) == expected


def test_tidy_citations_dedupes_and_reattaches_trailing_marker():
    assert tidy_citations("It may be cancelled. [1][1][2]") == "It may be cancelled. [1][2]"
    assert tidy_citations("A [2] [2] B [1]") == "A [2] B [1]"
    assert tidy_citations("Refunds are processed weekly.\n\n[1]") == "Refunds are processed weekly. [1]"


def test_llm_answer_with_odd_citations_renders_as_plain_markers(store, settings):
    llm = FakeListChatModel(responses=[
        '{"answer": "It opens October 1, 2026【1】. File early 【1】【1】.", "confident": true, "used": [1]}'])
    r = AidDesk(store, llm, "fake", settings).ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "answered" and r.citations
    assert "【" not in r.text and "】" not in r.text
    assert r.text == "It opens October 1, 2026[1]. File early [1]."


# ---------- casual wording ------------------------------------------------------------------
def test_chat_spellings_are_normalized_before_coverage():
    assert _tokens("wen is the fafsa due for next yr??") == _tokens("When is the FAFSA due for next year?")
    assert _tokens("hey whats depauls school code for the fafsa") == {"school", "code", "fafsa"}
    assert "hour" in _tokens("hw many hrs is full time") and "hrs" not in _tokens("hw many hrs")


def test_filler_words_do_not_count_as_key_terms():
    assert _tokens("hey lol thanks, do i have to redo the fafsa every year or is once enough") == \
        {"redo", "fafsa", "year"}


def test_off_topic_words_still_count_against_coverage(store):
    # "parking"/"permit"/"cost" aren't in the aid pages; they must stay key terms, not be dropped
    q = "hey whats the cost of a parking permit lol"
    assert {"park", "permit", "cost"} <= _tokens(q)
    assert AidDesk.coverage(q, store.search(q, 5)) < 0.5


def test_chat_normalisation_only_replaces_whole_words():
    assert normalize_chat("Rural students under max") == "rural students under maximum"
    assert normalize_chat("u r ok") == "you are ok"


def test_system_prompt_has_grounding_rules():
    from aiddesk.pipeline import SYSTEM_PROMPT
    p = SYSTEM_PROMPT.lower()
    assert "never define or explain a term from general knowledge" in p
    assert "keep every condition and qualifier" in p and 'do not write "may"' in p
    assert "right after the sentence" in p and "never group citations at the end" in p
    assert "specific aid or academic year" in p


def _recording_llm(seen):
    """A fake model that records the prompt it was given and returns a valid cited answer."""
    def reply(prompt_value):
        seen.append(prompt_value.to_messages())
        return AIMessage(content='{"answer": "A Pell Grant can be reduced if you enroll in fewer '
                                 'hours [1].", "confident": true, "used": [1]}')
    return RunnableLambda(reply)


def test_own_record_questions_get_the_general_terms_rule(store, settings):
    seen = []
    d = AidDesk(store, _recording_llm(seen), "fake", settings)
    r = d.ask("Why hasn't my refund been processed yet?")  # passes gate 1 on the fixture
    system, human = seen[0][0].content, seen[0][1].content
    assert "never state anything about their account" in system
    assert 'do not write "your grant was reduced because' in system.lower()
    assert "general rule in general terms only" in human  # the reminder is on this question
    assert r.handoff_reason == "account_specific" and r.handoff_office is not None  # staff card


def test_general_questions_do_not_get_the_own_record_note(store, settings):
    seen = []
    AidDesk(store, _recording_llm(seen), "fake", settings).ask("How is financial aid paid out?")
    assert seen and "general rule in general terms only" not in seen[0][1].content


def raising_llm(exc):
    """A stand-in chat model that fails the way a provider SDK does."""
    def boom(_):
        raise exc
    return RunnableLambda(boom)


def groq_429(retry_after="7"):
    import groq
    import httpx
    resp = httpx.Response(429, headers={"retry-after": retry_after},
                          request=httpx.Request("POST", "https://api.groq.com/openai/v1/chat/completions"))
    return groq.RateLimitError("Rate limit reached: tokens per minute (TPM) limit 6000", response=resp, body=None)


def test_llm_rate_limit_hands_off_with_friendly_message(store, settings):
    d = AidDesk(store, raising_llm(groq_429()), "fake", settings)
    r = d.ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "handoff" and r.handoff_reason == "llm_unavailable"
    assert r.handoff_office is not None and r.handoff_office.key == "finaid"
    assert r.text.startswith("I can't answer right now") and "Financial Aid staff" in r.text
    assert r.rate_limited and r.retry_after == 7.0 and "RateLimitError" in r.error


def test_llm_outage_hands_off_but_is_not_marked_rate_limited(store, settings):
    d = AidDesk(store, raising_llm(ConnectionError("Connection reset by peer")), "fake", settings)
    r = d.ask("When can I submit the FAFSA for 2027-28?")
    assert r.status == "handoff" and r.handoff_reason == "llm_unavailable"
    assert not r.rate_limited and r.retry_after is None


# ---------- referrals ----------------------------------------------------------------
def test_refers_isss(desk):
    r = desk.ask("Can I work off campus on an F-1 visa?")
    assert r.status == "referred" and r.referrals[0].key == "isss"


def test_refers_registrar(desk):
    r = desk.ask("How do I request an official transcript?")
    assert r.status == "referred" and r.referrals[0].key == "registrar"


def test_refers_student_accounts(desk):
    r = desk.ask("How do I enroll in a payment plan through ePay?")
    assert r.status == "referred" and r.referrals[0].key == "student_accounts"


def test_mixed_question_answers_and_refers(desk):
    r = desk.ask("As an F-1 student, how many credit hours is full-time for graduate financial aid?")
    assert r.status == "answered"
    assert any(o.key == "isss" for o in r.referrals)


@pytest.mark.parametrize("q", [
    "need proof im enrolled for my car insurance",
    "Can I get proof that I'm enrolled?",
    "Where do I get proof of enrolment for my landlord?",  # British spelling
    "I need proof of enrollment",
    "how do i get an enrollment letter",
])
def test_proof_of_enrollment_variants_go_to_registrar(q):
    r = route(q)
    assert r.refer_only and r.referrals[0].key == "registrar"


def test_route_splits_two_in_one_question():
    r = route("can i get a travel signature on my i-20 and also when do aid refunds come out")
    assert [o.key for o in r.referrals] == ["isss"] and r.is_financial_aid
    assert r.aid_part == "when do aid refunds come out"
    # "refunds" next to an ISS topic is an aid topic; next to a billing topic it is Student Accounts'
    assert route("I-20 travel signature, and also when do refunds come out?").is_financial_aid
    assert route("Are refunds sent by direct deposit?").refer_only
    # an aid-only question with "and" in it is left whole
    assert route("Do loans and grants count toward my aid?").aid_part == "Do loans and grants count toward my aid?"


class _RecordingRetriever:
    def __init__(self, inner):
        self.inner, self.queries = inner, []

    def search(self, query, k=5):
        self.queries.append(query)
        return self.inner.search(query, k)


def test_two_in_one_answers_aid_part_and_refers_the_rest(store, settings):
    retriever = _RecordingRetriever(store)
    d = AidDesk(retriever, None, "extractive", settings)
    r = d.ask("Can I get a travel signature on my I-20, and also how often are refunds processed?")
    # only the aid part is retrieved and answered...
    assert retriever.queries == ["how often are refunds processed?"]
    assert r.status == "answered" and r.citations and "weekly" in r.text.lower()
    # ...and the I-20 part still gets the ISS referral card
    assert [o.key for o in r.referrals] == ["isss"]
    assert r.question.startswith("Can I get a travel signature")  # the log keeps the full question


def test_route_plain_aid_question():
    rt = route("What happens if my FAFSA is selected for verification?")
    assert rt.is_financial_aid and not rt.referrals


# ---------- privacy -----------------------------------------------------------------
def test_redacts_pii():
    text, found = redact("My SSN is 123-45-6789, ID 1234567, email a.b@depaul.edu, call 312-555-0199")
    assert found
    for leaked in ["123-45-6789", "1234567", "a.b@depaul.edu", "312-555-0199"]:
        assert leaked not in text


def test_pii_never_reaches_log(desk, tmp_path):
    log = Log(tmp_path / "t.db")
    r = desk.ask("My student ID is 2345678, how is aid paid out?")
    log.record(r)
    assert "2345678" not in log.rows()[0]["question"]
    assert r.pii_redacted


def test_account_specific_detection():
    assert is_account_specific("Why was my Pell grant reduced?")
    assert is_account_specific("My refund still hasn't arrived")
    assert not is_account_specific("How do I add DePaul to my FAFSA?")
    assert not is_account_specific("When is the FAFSA priority deadline?")


def test_account_specific_answers_general_rule_and_offers_staff(desk):
    r = desk.ask("Why hasn't my refund been processed yet?")
    assert r.status == "answered" and r.handoff_reason == "account_specific" and r.show_handoff


# ---------- escalation log ------------------------------------------------------------
def test_thumbs_down_becomes_escalation(desk, tmp_path):
    log = Log(tmp_path / "t.db")
    rid = log.record(desk.ask("How often are refunds processed?"))
    log.feedback(rid, helpful=False)
    row = log.rows()[0]
    assert row["feedback"] == 0 and row["reason"] == "thumbs_down"
    log.update(rid, True, "Added the refunds FAQ")
    assert log.rows()[0]["resolved"] == 1


# ---------- ingest + persistence -----------------------------------------------------------
def test_html_cleaning_drops_nav_and_keeps_content():
    title, text = html_to_text((Path(__file__).parent / 'fixtures' / 'sample.html').read_text())
    assert title == "Important Dates"
    assert "priority" in text and "Skip to main content" not in text and "Footer links" not in text


def test_html_cleaning_keeps_collapsed_accordion_content():
    html = """<main><h1>Contact Us</h1>
    <button aria-controls="panel-1" aria-expanded="false"><span>Collapsed More info accordion</span></button>
    <h2>More info</h2>
    <div id="panel-1" aria-hidden="true"><p>Counseling Line (312) 555-0100</p></div>
    <span aria-hidden="true">decorative icon</span></main>"""
    _, text = html_to_text(html)
    assert "Counseling Line" in text and "More info" in text
    assert "Collapsed" not in text  # toggle button's screen-reader label is dropped
    assert "decorative icon" not in text  # other aria-hidden elements are still removed


def test_source_title_overrides_fetched_title():
    page = {"title": "6c35427a25164104974f4e2f6b9aeb09", "text": "..."}
    apply_source(page, {"url": "https://x/doc.pdf", "topic": "documents", "title": "Verification Guide"})
    assert page["title"] == "Verification Guide" and page["topic"] == "documents"
    plain = apply_source({"title": "Refunds"}, {"url": "https://x/refunds"})
    assert plain["title"] == "Refunds" and plain["topic"] == "general"


def test_html_cleaning_keeps_inline_links_inside_the_sentence():
    html = ('<main><h1>Apply</h1><p>Go to <a href="https://studentaid.gov">studentaid.gov</a> and '
            'complete the <strong>FAFSA</strong> online.</p><p>Second paragraph here.</p></main>')
    _, text = html_to_text(html)
    assert "Go to studentaid.gov and complete the FAFSA online." in text
    assert "online.\nSecond paragraph" in text  # block elements still break lines


# ---------- extractive sentence pairing -----------------------------------------------------
BUSINESS_PAGE = {
    "url": "https://business.depaul.edu/admission-aid/tuition-aid",
    "title": "Graduate Tuition and Aid",
    "topic": "fafsa",
    "text": (
        "Applying for Financial Aid\n"
        "U.S. citizens and permanent residents (green card holders) may apply for federal financial aid. "
        "Go to studentaid.gov and complete the Free Application for Federal Student Aid (FAFSA) online. "
        "DePaul’s university code is 001671. You’ll need to complete a FAFSA for each academic "
        "year that you want to receive financial aid.\n"
        "Federal Direct Stafford Loans allow students to borrow money from the federal government to pay "
        "for university expenses. These loans are processed directly through the Office of Financial Aid."
    ),
}


@pytest.fixture(scope="module")
def live_like_desk():
    """Fixture corpus as the live site is now: the code is no longer on the apply page, only
    on the business school page, split across two sentences from the word 'FAFSA'."""
    pages = [json.loads(l) for l in FIXTURE.read_text().splitlines() if l.strip()]
    pages = [p for p in pages if "001671" not in p["text"]] + [BUSINESS_PAGE]
    store = FaissStore.build(chunk_pages(pages, 900, 150), TfidfEmbeddings())
    return AidDesk(store, None, "extractive", Settings(embedder="tfidf", llm_provider="none"))


def test_school_code_answered_from_business_page_by_pairing_sentences(live_like_desk):
    r = live_like_desk.ask("What is DePaul's FAFSA school code?")
    assert r.status == "answered"
    # the business page is the first source, and the code is quoted from it
    assert r.citations[0].url == BUSINESS_PAGE["url"] and r.citations[0].n == 1
    # both sentences are quoted together, in one bullet cited to that page
    bullet = next(l for l in r.text.splitlines() if "001671" in l)
    assert bullet == ("- Go to studentaid.gov and complete the Free Application for Federal Student Aid "
                      "(FAFSA) online. DePaul’s university code is 001671. [1]")


@pytest.mark.parametrize("q", [
    "How much does a parking permit cost at Lincoln Park?",
    "Who is the best professor for CSC 421?",
    "Can you lend me money for rent?",
    "What is the GPA cutoff for the dean's list?",
])
def test_off_topic_still_handed_off_with_pairing(live_like_desk, q):
    r = live_like_desk.ask(q)
    assert r.status == "handoff" and r.handoff_reason == "low_retrieval"


class _StubRetriever:
    def __init__(self, hits):
        self.hits = hits

    def search(self, query, k=5):
        return self.hits


def test_pairing_cannot_bypass_gate_1(settings):
    # Two adjacent sentences that together cover the off-topic question, but only weakly retrieved.
    doc = Document(page_content=(
        "Campus Services\nEvery permit is sold online through the campus services portal each term. "
        "Parking in the garage is first come, first served for all visitors."), metadata={"url": "u", "title": "t"})
    hits = [Hit(doc, 0.05)]  # below the TF-IDF min_score (0.12)
    desk = AidDesk(_StubRetriever(hits), None, "extractive", settings)
    q = "How much does a parking permit cost?"
    _, confident, _ = desk._extractive(q, hits)
    assert confident  # the pair alone would produce an answer...
    r = desk.ask(q)
    assert r.status == "handoff" and r.handoff_reason == "low_retrieval"  # ...but gate 1 stops it first


def test_pairing_never_crosses_chunks(settings):
    # 'FAFSA' ends chunk A and 'code 001671' starts chunk B: no pair, so no answer.
    a = Document(page_content="Page\nComplete the Free Application for Federal Student Aid (FAFSA) online.",
                 metadata={"url": "u", "title": "t"})
    b = Document(page_content="Page\nDePaul’s university code is 001671 for all students.",
                 metadata={"url": "u", "title": "t"})
    desk = AidDesk(_StubRetriever([]), None, "extractive", settings)
    _, confident, _ = desk._extractive("What is DePaul's FAFSA school code?", [Hit(a, 0.9), Hit(b, 0.9)])
    assert not confident


def test_fastembed_min_score_default(monkeypatch):
    # Tuned on the real index (Dec 2026): in-scope questions scored 0.711+, off-topic 0.671 max.
    from aiddesk.config import Settings
    monkeypatch.delenv("AIDDESK_MIN_SCORE_FASTEMBED", raising=False)
    s = Settings(embedder="fastembed")
    assert s.min_score == 0.70


def test_store_roundtrip(store, tmp_path):
    store.save(tmp_path / "idx")
    loaded = FaissStore.load(tmp_path / "idx")
    a = store.search("FAFSA school code", 3)
    b = loaded.search("FAFSA school code", 3)
    assert [h.url for h in a] == [h.url for h in b]
