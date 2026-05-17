import os
import pytest


@pytest.fixture(autouse=True)
def isolated_config(tmp_path, monkeypatch):
    """Point notes.config at a throwaway dir so tests never touch real config."""
    cfg_dir = tmp_path / "config" / "gedit-notes"
    monkeypatch.setenv("HOME", str(tmp_path / "config" / ".." ))
    # Direct override is set per-test where needed; see test_config.py.
    yield
    if os.path.isdir(cfg_dir):
        pass
