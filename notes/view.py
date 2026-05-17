from gi.repository import GObject, Gedit


class NotesViewActivatable(GObject.Object, Gedit.ViewActivatable):
    view = GObject.Property(type=Gedit.View)

    def __init__(self):
        GObject.Object.__init__(self)

    def do_activate(self):
        # Tier 2.5 decoration engine is implemented in Plan 2.
        pass

    def do_deactivate(self):
        pass
