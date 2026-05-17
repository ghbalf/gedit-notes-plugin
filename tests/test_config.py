import notes.config as config


def test_load_returns_defaults_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_PATH", str(tmp_path / "nope.json"))
    cfg = config.load()
    assert cfg["vault_path"] == ""
    assert cfg["daily_note_path_format"] == "Daily/%Y-%m-%d.md"
    assert cfg["new_note_location"] == "vault_root"


def test_save_then_load_roundtrip(tmp_path, monkeypatch):
    p = tmp_path / "sub" / "config.json"
    monkeypatch.setattr(config, "_DIR", str(p.parent))
    monkeypatch.setattr(config, "_PATH", str(p))
    config.save({"vault_path": "/notes", "extra": 1})
    cfg = config.load()
    assert cfg["vault_path"] == "/notes"
    assert cfg["daily_note_path_format"] == "Daily/%Y-%m-%d.md"  # default merged
    assert cfg["extra"] == 1


def test_corrupt_file_falls_back_to_defaults(tmp_path, monkeypatch):
    p = tmp_path / "config.json"
    p.write_text("{ not json")
    monkeypatch.setattr(config, "_PATH", str(p))
    assert config.load()["vault_path"] == ""
