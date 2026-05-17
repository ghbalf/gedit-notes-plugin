from gi.repository import GObject, Gedit

from . import config
from .index.service import IndexService


class NotesAppActivatable(GObject.Object, Gedit.AppActivatable):
    app = GObject.Property(type=Gedit.App)

    def __init__(self):
        GObject.Object.__init__(self)
        self.index = None

    def do_activate(self):
        cfg = config.load()
        self.index = IndexService(cfg.get("vault_path", ""))
        self.index.start()
        # Expose the index to other scopes via the app object.
        self.app.notes_index = self.index

    def do_deactivate(self):
        if self.index is not None:
            self.index.stop()
            self.index = None
        if hasattr(self.app, "notes_index"):
            del self.app.notes_index
