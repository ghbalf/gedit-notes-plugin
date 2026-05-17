from notes.core.vault import NoteMeta, VaultModel


def v_with(*paths):
    v = VaultModel()
    for p in paths:
        v.update_note(NoteMeta(path=p, title="T"))
    return v


def test_exact_stem_case_sensitive():
    v = v_with("/vault/Note A.md", "/vault/sub/Other.md")
    assert v.resolve("Note A") == "/vault/Note A.md"


def test_case_insensitive_fallback():
    v = v_with("/vault/Note A.md")
    assert v.resolve("note a") == "/vault/Note A.md"


def test_shortest_path_tiebreak():
    v = v_with("/vault/deep/x/Dup.md", "/vault/Dup.md")
    assert v.resolve("Dup") == "/vault/Dup.md"


def test_folder_qualified_suffix_match():
    v = v_with("/vault/sub/Page.md", "/vault/Page.md")
    assert v.resolve("sub/Page") == "/vault/sub/Page.md"


def test_unresolved_returns_none():
    assert v_with("/vault/A.md").resolve("Missing") is None


def test_trailing_md_is_stripped():
    v = v_with("/vault/A.md")
    assert v.resolve("A.md") == "/vault/A.md"
