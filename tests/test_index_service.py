from notes.index.service import IndexService


def test_scan_sync_builds_model_with_titles_links_tags(tmp_path):
    (tmp_path / "A.md").write_text("# Alpha\nlinks to [[B]] #proj\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "B.md").write_text("plain note, no h1\n")

    svc = IndexService(str(tmp_path))
    svc.scan_sync()

    assert sorted(svc.model.paths()) == sorted(
        [str(tmp_path / "A.md"), str(tmp_path / "sub" / "B.md")]
    )
    assert svc.model.resolve("B") == str(tmp_path / "sub" / "B.md")
    assert svc.model.backlinks(str(tmp_path / "sub" / "B.md")) == [
        str(tmp_path / "A.md")
    ]
    assert svc.model.tags() == {"proj": [str(tmp_path / "A.md")]}


def test_title_falls_back_to_filename(tmp_path):
    (tmp_path / "No Heading.md").write_text("body only\n")
    svc = IndexService(str(tmp_path))
    svc.scan_sync()
    titles = dict(svc.model.titles())
    assert titles[str(tmp_path / "No Heading.md")] == "No Heading"


def test_reindex_path_removes_deleted_file(tmp_path):
    f = tmp_path / "Gone.md"
    f.write_text("# Gone\n")
    svc = IndexService(str(tmp_path))
    svc.scan_sync()
    assert svc.model.paths() == [str(f)]
    f.unlink()
    svc.reindex_path(str(f))
    assert svc.model.paths() == []


def test_missing_vault_is_inert(tmp_path):
    svc = IndexService(str(tmp_path / "does-not-exist"))
    svc.scan_sync()  # must not raise
    assert svc.model.paths() == []
