import pytest


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Safety net so no test can read or write the real
    ~/.config/gedit-notes. notes.config does not exist until a later task,
    so do nothing until it is importable; tests that need specific config
    still override notes.config._PATH explicitly."""
    try:
        import notes.config as config
    except Exception:
        return
    cfg_dir = tmp_path / "gedit-notes"
    monkeypatch.setattr(config, "_DIR", str(cfg_dir), raising=False)
    monkeypatch.setattr(config, "_PATH", str(cfg_dir / "config.json"), raising=False)
