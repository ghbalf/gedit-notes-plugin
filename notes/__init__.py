# Gedit plugin entry point. The Gedit typelib only exists inside gedit's
# embedded interpreter, so guard the activatable imports: headless pytest
# imports notes.core.* without pulling in any gi/Gedit code.
try:
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gedit  # noqa: F401
except (ImportError, ValueError):
    pass
else:
    from .app import NotesAppActivatable  # noqa: F401
    from .window import NotesWindowActivatable  # noqa: F401
    from .view import NotesViewActivatable  # noqa: F401
