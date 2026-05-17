from gi.repository import GObject, Gedit


class NotesWindowActivatable(GObject.Object, Gedit.WindowActivatable):
    window = GObject.Property(type=Gedit.Window)

    def __init__(self):
        GObject.Object.__init__(self)
        self._handlers = []

    def do_activate(self):
        # Reindex a document when it is saved anywhere in this window.
        hid = self.window.connect("tab-added", self._on_tab_added)
        self._handlers.append((self.window, hid))

    def do_deactivate(self):
        for obj, hid in self._handlers:
            obj.disconnect(hid)
        self._handlers = []

    def _on_tab_added(self, _window, tab):
        doc = tab.get_document()
        hid = doc.connect("saved", self._on_saved)
        self._handlers.append((doc, hid))

    def _on_saved(self, doc, *_args):
        app = self.window.get_application()
        index = getattr(app, "notes_index", None)
        location = doc.get_file().get_location()
        if index is not None and location is not None:
            index.reindex_path(location.get_path())
