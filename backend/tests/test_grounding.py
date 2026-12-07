import json

from langchain_core.language_models.fake_chat_models import FakeListChatModel

from aiddesk.grounding import Grounder, WindowIndex
from aiddesk.pipeline import GROUNDING_FALLBACK_MODE, AidDesk, _tokens

Q = "When can I submit the FAFSA for 2027-28?"
DATES = "Important Dates"
OPENS = "the FAFSA and the Alternative Application for Illinois Financial Aid can be submitted starting October 1, 2026"
EARLY = "Many aid programs are first-come, first-served, so filing early matters"
INVENTED = "Students should text the Dean of Students to reserve a FAFSA appointment slot every Sunday"


def llm_says(answer: str, used=None):
    body = {"answer": answer, "confident": True}
    if used is not None:
        body["used"] = used
    return FakeListChatModel(responses=[json.dumps(body)])


def hit_no(store, title):
    """1-based position of a page among the hits for Q (the model's passage numbers)."""
    return next(i for i, h in enumerate(store.search(Q, 5), 1) if h.title.startswith(title))


def other_page(store):
    return next(i for i, h in enumerate(store.search(Q, 5), 1) if not h.title.startswith(DATES))


def test_supported_answer_is_untouched(store, settings):
    d = hit_no(store, DATES)
    r = AidDesk(store, llm_says(f"For 2027-28, {OPENS} [{d}]. {EARLY} [{d}]."), "fake", settings).ask(Q)
    assert r.status == "answered" and r.mode == "fake (grounding: ok)"
    assert r.text == f"For 2027-28, {OPENS} [1]. {EARLY} [1]."
    assert r.grounding["path"] == "ok" and r.grounding["checked"] == 2


def test_wrong_citation_is_re_pointed_to_the_supporting_page(store, settings):
    wrong = other_page(store)
    r = AidDesk(store, llm_says(f"For 2027-28, {OPENS} [{wrong}]."), "fake", settings).ask(Q)
    assert r.status == "answered" and r.mode == "fake (grounding: re-cited)"
    assert [c.title for c in r.citations] == [DATES]
    assert r.text.endswith("[1].")


def test_uncited_sentence_is_dropped_never_given_a_citation(store, settings):
    d = hit_no(store, DATES)
    # the first sentence is supported by the Dates page, but the model didn't cite it
    r = AidDesk(store, llm_says(f"For 2027-28, {OPENS}. {EARLY} [{d}]."), "fake", settings).ask(Q)
    assert r.mode == "fake (grounding: trimmed)"
    assert r.text == f"{EARLY} [1]."
    assert r.grounding["uncited"] == [f"For 2027-28, {OPENS}."]


def test_one_unsupported_sentence_of_four_is_dropped(store, settings):
    d = hit_no(store, DATES)
    answer = (f"For 2027-28, {OPENS} [{d}]. {EARLY} [{d}]. {INVENTED} [{d}]. "
              f"The summer financial aid application opens in Campus Connect each April [{d}].")
    r = AidDesk(store, llm_says(answer), "fake", settings).ask(Q)
    assert r.status == "answered" and r.mode == "fake (grounding: trimmed)"
    assert "Dean" not in r.text and "first-come" in r.text and "April" in r.text
    assert r.grounding["dropped"] == [INVENTED + "."]


FINED = "Late filers are fined fifty dollars by the bursar"


def test_one_supported_sentence_left_is_shown_instead_of_falling_back(store, settings):
    d = hit_no(store, DATES)
    answer = f"{INVENTED} [{d}]. {FINED} [{d}]. {EARLY} [{d}]."
    r = AidDesk(store, llm_says(answer), "fake", settings).ask(Q)
    assert r.status == "answered" and r.mode == "fake (grounding: trimmed)"
    assert r.text == f"{EARLY} [1]."


def test_falls_back_to_extractive_only_when_no_sentence_is_supported(store, settings):
    d = hit_no(store, DATES)
    r = AidDesk(store, llm_says(f"{INVENTED} [{d}]. {FINED} [{d}]."), "fake", settings).ask(Q)
    assert r.mode == GROUNDING_FALLBACK_MODE == "extractive (grounding fallback)"
    assert r.status == "answered" and r.citations  # the extractive answer is still cited
    assert "Dean" not in r.text and r.text.startswith("Here's what the official pages say")
    assert r.grounding["path"] == "fallback"


def test_hands_off_when_the_extractive_fallback_also_fails(store, settings):
    d = hit_no(store, DATES)
    desk = AidDesk(store, llm_says(f"{INVENTED} [{d}]."), "fake", settings)
    desk._extractive = lambda q, hits: ("", False, [])  # no quotable sentence
    r = desk.ask(Q)
    assert r.status == "handoff" and r.handoff_reason == "model_unsure"
    assert r.mode == GROUNDING_FALLBACK_MODE and r.grounding["path"] == "fallback"


def test_a_changed_number_is_not_supported(store, settings):
    hits = store.search(Q, 5)
    g = Grounder(WindowIndex(store.embedder), settings.grounding_min_support, settings.grounding_min_overlap, _tokens)
    d = hit_no(store, DATES)
    good = g.check(f"For 2027-28, {OPENS} [{d}].", hits)
    bad = g.check(f"For 2027-28, {OPENS.replace('October 1', 'October 15')} [{d}].", hits)
    assert good.path == "ok" and bad.path == "fallback"


def test_bullets_and_line_breaks_survive_the_check(store, settings):
    d = hit_no(store, DATES)
    answer = f"Here's what applies:\n\n- For 2027-28, {OPENS} [{d}].\n- {EARLY} [{d}]."
    r = AidDesk(store, llm_says(answer), "fake", settings).ask(Q)
    assert r.text == f"Here's what applies:\n\n- For 2027-28, {OPENS} [1].\n- {EARLY} [1]."


def test_marker_missing_from_used_is_kept_not_deleted(store, settings):
    settings.grounding = False  # check the renumbering fix on its own
    d, other = hit_no(store, DATES), other_page(store)
    r = AidDesk(store, llm_says(f"It opens October 1, 2026 [{d}]. See also [{other}].", used=[d]), "fake",
                settings).ask(Q)
    assert r.text == "It opens October 1, 2026 [1]. See also [2]."
    assert len(r.citations) == 2 and r.mode == "fake"


def test_raw_model_output_is_kept_for_tracing(store, settings):
    d = hit_no(store, DATES)
    raw = json.dumps({"answer": f"For 2027-28, {OPENS} [{d}].", "confident": True})
    r = AidDesk(store, FakeListChatModel(responses=[raw]), "fake", settings).ask(Q)
    assert r.raw_output == raw


def test_window_index_saves_and_loads(store, tmp_path):
    idx = WindowIndex.build(store.docs, store.embedder)
    idx.save(tmp_path)
    loaded = WindowIndex.load(tmp_path, store.embedder)
    assert set(loaded.vectors) == set(idx.vectors) and len(loaded.vectors) == len({d.page_content for d in store.docs})
