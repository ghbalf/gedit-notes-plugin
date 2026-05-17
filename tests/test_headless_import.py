import importlib


def test_core_imports_without_gedit():
    # Importing core must succeed headless and must NOT import the gi-bound
    # activatable modules (guard in notes/__init__.py must swallow the
    # missing Gedit typelib).
    import notes.core  # triggers notes/__init__.py guard

    mod = importlib.import_module("notes.core")
    assert mod is not None

    import sys
    assert "notes.app" not in sys.modules
    assert "notes.window" not in sys.modules
    assert "notes.view" not in sys.modules
