"""Fast check of how excerpts are chosen. No model or database calls."""
from agent_09_policy_assistant.agent import select_excerpts
from agent_09_policy_assistant.search import SearchHit


def hit(chunk_id, document_id, section, similarity):
    return SearchHit(
        chunk_id=chunk_id, document_id=document_id, title=document_id, version="1",
        owner="owner", status="current", allowed_roles=["all"],
        section_title=section, content="text", score=0.0, similarity=similarity,
    )


def test_most_relevant_section_wins_the_per_document_slot():
    hits = [
        hit(1, "SOP-013", "Procedure", 0.65),
        hit(2, "SOP-002", "Procedure", 0.80),
        hit(3, "SOP-002", "Purpose", 0.75),
        hit(4, "SOP-002", "Contacts", 0.84),
        hit(5, "SOP-007", "Procedure", 0.62),
    ]
    chosen = [(h.document_id, h.section_title) for h in select_excerpts(hits)]
    assert ("SOP-002", "Contacts") in chosen
    assert ("SOP-002", "Procedure") in chosen
    assert ("SOP-002", "Purpose") not in chosen
    assert len(chosen) == 4


def test_weak_and_unscored_hits_are_dropped():
    hits = [hit(1, "SOP-001", "Rules", 0.30), hit(2, "SOP-001", "Purpose", None)]
    assert select_excerpts(hits) == []
