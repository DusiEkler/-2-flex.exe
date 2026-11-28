"""The link limit must never drop facts added in the current revision."""

from app.engine.evaluate import MAX_LINKS, _known


def test_known_filters_unknown_and_duplicate_ids():
    assert _known(["f1", "f9", "f1", "f2"], {"f1", "f2"}) == ["f1", "f2"]


def test_new_facts_survive_the_link_limit():
    ids = [f"f{i}" for i in range(1, MAX_LINKS + 3)]  # more links than the limit, new one last
    kept = _known(ids, set(ids), MAX_LINKS, keep={ids[-1]})
    assert len(kept) == MAX_LINKS
    assert kept[0] == ids[-1]