from notes.core.vault import NoteMeta, VaultModel


def test_backlinks_resolves_targets_to_paths():
    v = VaultModel()
    v.update_note(NoteMeta("/v/Index.md", "Index", links=["A", "B"]))
    v.update_note(NoteMeta("/v/A.md", "A", links=["B"]))
    v.update_note(NoteMeta("/v/B.md", "B", links=[]))
    assert v.backlinks("/v/B.md") == ["/v/A.md", "/v/Index.md"]
    assert v.backlinks("/v/A.md") == ["/v/Index.md"]
    assert v.backlinks("/v/Index.md") == []


def test_tags_aggregates_paths_sorted():
    v = VaultModel()
    v.update_note(NoteMeta("/v/a.md", "a", tags=["proj", "idea"]))
    v.update_note(NoteMeta("/v/b.md", "b", tags=["proj"]))
    assert v.tags() == {"idea": ["/v/a.md"], "proj": ["/v/a.md", "/v/b.md"]}
