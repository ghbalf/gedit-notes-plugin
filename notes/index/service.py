"""Vault index. Imports only GObject/Gio/GLib (no Gedit/Gtk) so it is
headless-testable via scan_sync()."""
import os

from gi.repository import GObject, Gio, GLib

from ..core import mdparse
from ..core.vault import NoteMeta, VaultModel


class IndexService(GObject.Object):
    __gsignals__ = {
        "vault-changed": (GObject.SignalFlags.RUN_FIRST, None, ()),
    }

    def __init__(self, vault_path):
        GObject.Object.__init__(self)
        self.vault_path = vault_path or ""
        self.model = VaultModel()
        self._monitors = []
        self._debounce = {}

    # --- lifecycle -----------------------------------------------------
    def start(self):
        if not self._valid():
            return
        self._scan_async()
        self._watch_tree()

    def stop(self):
        for m in self._monitors:
            m.cancel()
        self._monitors = []

    def _valid(self):
        return bool(self.vault_path) and os.path.isdir(self.vault_path)

    # --- scanning ------------------------------------------------------
    def _iter_md(self):
        for root, _dirs, files in os.walk(self.vault_path):
            for fn in files:
                if fn.endswith(".md"):
                    yield os.path.join(root, fn)

    def scan_sync(self):
        """Synchronous full scan (used by tests and as the worker body)."""
        if not self._valid():
            return
        for path in self._iter_md():
            self._index_file(path)

    def _scan_async(self):
        files = list(self._iter_md())

        def step(i):
            if i >= len(files):
                self.emit("vault-changed")
                return False
            self._index_file(files[i])
            GLib.idle_add(step, i + 1)
            return False

        GLib.idle_add(step, 0)

    # --- indexing ------------------------------------------------------
    def reindex_path(self, path):
        if os.path.isfile(path):
            self._index_file(path)
        else:
            self.model.remove_note(path)
        self.emit("vault-changed")

    def _index_file(self, path):
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                text = f.read()
            mtime = os.stat(path).st_mtime
        except OSError:
            return
        spans = mdparse.parse_spans(text)
        links = [s.data["target"] for s in spans if s.kind in ("wikilink", "embed")]
        tags = [s.data["name"] for s in spans if s.kind == "tag"]
        self.model.update_note(
            NoteMeta(
                path=path,
                title=self._title(path, text),
                links=links,
                tags=tags,
                mtime=mtime,
            )
        )

    @staticmethod
    def _title(path, text):
        for line in text.split("\n"):
            s = line.strip()
            if s.startswith("# "):
                return s[2:].strip()
        return os.path.splitext(os.path.basename(path))[0]

    # --- watching ------------------------------------------------------
    def _watch_tree(self):
        for root, _dirs, _files in os.walk(self.vault_path):
            gfile = Gio.File.new_for_path(root)
            mon = gfile.monitor_directory(Gio.FileMonitorFlags.WATCH_MOVES, None)
            mon.connect("changed", self._on_changed)
            self._monitors.append(mon)

    def _on_changed(self, _monitor, gfile, _other, _event):
        path = gfile.get_path()
        if not path or not path.endswith(".md"):
            return
        if path in self._debounce:
            return
        self._debounce[path] = True

        def flush():
            self._debounce.pop(path, None)
            self.reindex_path(path)
            return False

        GLib.timeout_add(300, flush)
