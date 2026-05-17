from notes.core.fuzzy import rank


def test_non_subsequence_is_filtered_out():
    assert rank("xyz", ["alpha", "beta"]) == []


def test_consecutive_and_boundary_beats_scattered():
    out = rank("pl", ["a-plan", "peculiarly-late"])
    assert out[0] == "a-plan"


def test_empty_query_returns_all_stable():
    assert rank("", ["b", "a"]) == ["a", "b"]
