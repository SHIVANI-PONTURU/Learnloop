"""First-run questionnaire: belief seeding and its provenance."""
from __future__ import annotations

import json

import pytest

from learnloop.coevolution import SKILL_AREAS, CoEvolution
from learnloop.trace import JsonlTraceStore, Tracer, event_types as et
from learnloop.web.db import Onboarding
from learnloop.web.prefs import DEFAULTS, prefs_context_block, validate


def _coevo(tmp_path, enabled=True):
    return CoEvolution("user_1", tmp_path, enabled=enabled)


def test_experience_sets_a_baseline_for_every_skill(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={}, experience="confident")
    for skill in SKILL_AREAS:
        assert c.models["ai_model_of_learner"]["skills"][skill]["level"] == 0.60


def test_beginner_deliberately_changes_nothing(tmp_path):
    """0.3 is the cold-start default, so saying "new to programming" is a no-op."""
    c = _coevo(tmp_path)
    before = json.loads(json.dumps(c.models["ai_model_of_learner"]["skills"]))
    c.apply_self_report(topics={}, experience="beginner")
    assert c.models["ai_model_of_learner"]["skills"] == before


def test_per_topic_rating_overrides_the_baseline(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"loops": 0.1}, experience="confident")
    skills = c.models["ai_model_of_learner"]["skills"]
    assert skills["loops"]["level"] == 0.1
    assert skills["functions"]["level"] == 0.60


def test_seeded_belief_keeps_cold_start_confidence(tmp_path):
    """The LEVEL is taken from the learner; the studio's certainty in it is not."""
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"loops": 0.9}, experience="confident")
    assert c.models["ai_model_of_learner"]["skills"]["loops"]["confidence"] == 0.2


def test_low_confidence_topic_raises_the_starting_hint_rung(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"debugging": 0.2}, experience="beginner")
    assert c.models["ai_model_of_learner"]["preferred_scaffolding"]["hint_level"] == 2


def test_comfortable_topics_leave_the_hint_rung_alone(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"loops": 0.8}, experience="some")
    assert c.models["ai_model_of_learner"]["preferred_scaffolding"]["hint_level"] == 1


def test_trust_signal_is_untouched(tmp_path):
    """Filling in a form is not the learner overriding a belief the studio held."""
    c = _coevo(tmp_path)
    before = c.models["trust_signal"]
    c.apply_self_report(topics={"loops": 0.2}, experience="some")
    assert c.models["trust_signal"] == before


@pytest.mark.parametrize("topics", [
    {"not_a_skill": 0.5},
    {"loops": "banana"},
    {"loops": None},
])
def test_junk_topics_are_ignored_not_fatal(tmp_path, topics):
    """The questionnaire's wording may change; stored answers must not break it."""
    c = _coevo(tmp_path)
    c.apply_self_report(topics=topics, experience="beginner")
    assert c.models["ai_model_of_learner"]["skills"]["loops"]["level"] == 0.3


def test_ratings_are_clamped(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"loops": 5.0, "strings": -2.0}, experience="")
    skills = c.models["ai_model_of_learner"]["skills"]
    assert skills["loops"]["level"] == 1.0
    assert skills["strings"]["level"] == 0.0


def test_gated_by_the_mutual_modelling_ablation(tmp_path):
    """The pre-registered ablation must switch the whole loop off, seeding too."""
    c = _coevo(tmp_path, enabled=False)
    assert c.apply_self_report(topics={"loops": 0.9}, experience="confident") == []


def test_seeding_persists_to_disk(tmp_path):
    c = _coevo(tmp_path)
    c.apply_self_report(topics={"loops": 0.15}, experience="some")
    reloaded = CoEvolution("user_1", tmp_path, enabled=True)
    assert reloaded.models["ai_model_of_learner"]["skills"]["loops"]["level"] == 0.15


def test_self_report_is_its_own_event_type():
    """Distinct from CORRECTION, which is the whole point: different provenance."""
    assert et.SELF_REPORT == "self_report"
    assert et.SELF_REPORT != et.CORRECTION


def test_every_seeded_belief_update_is_tagged_and_caused_by(tmp_path):
    """Mirrors what web/app.py::_seed_beliefs_from_self_report emits."""
    store = JsonlTraceStore(tmp_path / "traces")
    tracer = Tracer("onb_user_1", store)
    cause = tracer.emit(actor=et.LEARNER, type=et.SELF_REPORT,
                        payload={"topics": {"loops": 0.2}, "experience": "some",
                                 "source": "onboarding_questionnaire"})

    c = _coevo(tmp_path / "models")
    updates = c.apply_self_report(topics={"loops": 0.2}, experience="some")
    assert updates, "seeding produced no updates to audit"
    for up in updates:
        tracer.emit(actor=et.SYSTEM, type=et.BELIEF_UPDATE, caused_by=cause,
                    payload={**up, "source": "self_report"})

    events = store.load("onb_user_1")
    reports = [e for e in events if e.type == et.SELF_REPORT]
    beliefs = [e for e in events if e.type == et.BELIEF_UPDATE]
    assert len(reports) == 1
    assert beliefs, "no belief_update events written"
    for e in beliefs:
        assert e.payload["source"] == "self_report"
        assert e.caused_by == reports[0].id
        assert "before" in e.payload and "after" in e.payload


def test_belief_updates_record_before_and_after(tmp_path):
    """A belief update has to be reversible on paper, not just a new value."""
    c = _coevo(tmp_path)
    updates = c.apply_self_report(topics={"loops": 0.75}, experience="")
    loops = [u for u in updates if u["path"].endswith("skills.loops.level")]
    assert len(loops) == 1
    assert loops[0]["before"] == 0.3 and loops[0]["after"] == 0.75
    assert loops[0]["reason"]


def test_onboarding_row_public_shape():
    row = Onboarding(learner_id="user_1", completed=True,
                     languages=["python"], topics={"loops": 0.3})
    assert row.to_public() == {"completed": True, "languages": ["python"],
                               "topics": {"loops": 0.3}}


def test_onboarding_defaults_are_safe_when_empty():
    """A row created with no lists must not hand None to a caller that iterates."""
    row = Onboarding(learner_id="user_1")
    pub = row.to_public()
    assert pub["languages"] == [] and pub["topics"] == {}
    assert pub["completed"] is False


def test_hint_depth_is_clamped_to_the_ladder():
    assert validate({"hint_depth": 99}, DEFAULTS)["hint_depth"] == 5
    assert validate({"hint_depth": 0}, DEFAULTS)["hint_depth"] == 1
    assert validate({"hint_depth": 3}, DEFAULTS)["hint_depth"] == 3
    assert validate({"hint_depth": "three"}, DEFAULTS)["hint_depth"] == 5


def test_languages_appear_in_the_personalization_block():
    """The profile copy promises the agents know this, so it must actually ship."""
    block = prefs_context_block({**DEFAULTS, "languages": ["python", "java"]})
    assert "Python, Java" in block
    assert "Do not assume familiarity with any other language" in block


def test_no_languages_injects_nothing():
    assert prefs_context_block(DEFAULTS) == ""
    assert prefs_context_block({**DEFAULTS, "languages": []}) == ""


def test_languages_are_whitelisted_and_deduplicated():
    out = validate({"languages": ["Python", "python", "cobol", "R", ""]}, DEFAULTS)
    assert out["languages"] == ["python", "r"]


def test_languages_reject_non_list():
    out = validate({"languages": "python"}, DEFAULTS)
    assert out["languages"] == []
