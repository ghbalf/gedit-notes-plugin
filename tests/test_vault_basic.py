from notes.core.vault import NoteMeta, VaultModel


def make(path, title="T", links=None, tags=None, mtime=0.0):
    return NoteMeta(path=path, title=title, links=links or [], tags=tags or [],
                    mtime=mtime)


def test_update_and_paths_and_titles():
    v = VaultModel()
    v.update_note(make("/v/a.md", title="Alpha"))
    v.update_note(make("/v/b.md", title="Beta"))
    assert sorted(v.paths()) == ["/v/a.md", "/v/b.md"]
    assert sorted(v.titles()) == [("/v/a.md", "Alpha"), ("/v/b.md", "Beta")]


def test_remove_note_is_idempotent():
    v = VaultModel()
    v.update_note(make("/v/a.md"))
    v.remove_note("/v/a.md")
    v.remove_note("/v/a.md")  # must not raise
    assert v.paths() == []
