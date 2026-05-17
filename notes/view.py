"""Tier 2.5 reading engine — thin GTK adapter over notes.core.decorate.

Maps the pure planner's Deco list onto GtkTextTags on the live buffer.
Gated to Markdown documents under the configured vault. All decision
logic lives in notes.core.decorate (headless-tested); this file is the
irreducible gedit plumbing, verified by the Task 8 smoke checklist."""
import os

from gi.repository import GLib, GObject, Gedit, Pango

from . import config
from .core.decorate import plan_from

# tag name -> GtkTextTag construct properties. Priority is raised to the
# top after creation so these win over gedit's syntax highlighter while
# it keeps colouring (spike fact 2).
_TAGS = {
    "h1": {"scale": 2.0, "weight": Pango.Weight.BOLD},
    "h2": {"scale": 1.6, "weight": Pango.Weight.BOLD},
    "h3": {"scale": 1.3, "weight": Pango.Weight.BOLD},
    "h4": {"scale": 1.15, "weight": Pango.Weight.BOLD},
    "h5": {"scale": 1.05, "weight": Pango.Weight.BOLD},
    "h6": {"scale": 1.0, "weight": Pango.Weight.BOLD},
    "bold": {"weight": Pango.Weight.BOLD},
    "italic": {"style": Pango.Style.ITALIC},
    "code": {"family": "monospace"},
    "link": {"foreground": "#3584e4", "underline": Pango.Underline.SINGLE},
    "tag": {"foreground": "#3584e4"},
    "hidden": {"invisible": True},
}


class NotesViewActivatable(GObject.Object, Gedit.ViewActivatable):
    view = GObject.Property(type=Gedit.View)

    def __init__(self):
        GObject.Object.__init__(self)
        self._buf = None
        self._handlers = []
        self._timeout = 0
        self._fence_in = []
        self._dirty = None

    # -- libpeas lifecycle ------------------------------------------------

    def do_activate(self):
        buf = self.view.get_buffer()
        self._buf = buf

        table = buf.get_tag_table()
        for name, props in _TAGS.items():
            if table.lookup(name) is None:
                tag = buf.create_tag(name, **props)
                tag.set_priority(table.get_size() - 1)

        # Pre-edit signals give the TRUE earliest modified line (lines
        # before it are unmodified, so the cached entering-fence state at
        # that line stays valid). "changed" fires post-edit and would
        # mis-locate multi-line same-line-count replacements.
        self._handlers = [
            buf.connect("insert-text", self._on_edit),
            buf.connect("delete-range", self._on_edit),
            buf.connect("notify::cursor-position", self._schedule),
            buf.connect("notify::language", self._on_lang),
        ]
        self._redecorate()

    def do_deactivate(self):
        if self._timeout:
            GLib.source_remove(self._timeout)
            self._timeout = 0
        buf = self._buf
        if buf is None:
            return
        for hid in self._handlers:
            buf.disconnect(hid)
        self._handlers = []
        start, end = buf.get_bounds()
        for name in _TAGS:
            buf.remove_tag_by_name(name, start, end)
        self._buf = None

    # -- debounce ---------------------------------------------------------

    def _schedule(self, *_):
        # self._timeout == 0 means "no pending flush" (GLib.timeout_add
        # never returns 0), so a truthy value = a flush already queued.
        if self._timeout:
            return  # coalesce the burst
        self._timeout = GLib.timeout_add(40, self._flush)

    def _flush(self):
        self._timeout = 0
        self._redecorate()
        return False  # one-shot

    # -- gating -----------------------------------------------------------

    def _enabled(self):
        buf = self._buf
        if buf is None:
            return False
        lang = buf.get_language()
        if lang is None or lang.get_id() != "markdown":
            return False
        vault = config.load().get("vault_path", "")
        if not vault:
            return False
        gfile_obj = buf.get_file()
        if gfile_obj is None:
            return False
        gfile = gfile_obj.get_location()
        if gfile is None:
            return False  # unsaved buffer: no path to vault-check
        path = os.path.realpath(gfile.get_path())
        return path.startswith(os.path.realpath(vault) + os.sep)

    # -- active (reveal) lines -------------------------------------------

    def _active_lines(self):
        buf = self._buf
        active = {buf.get_iter_at_mark(buf.get_insert()).get_line()}
        sel = buf.get_selection_bounds()
        if sel:
            for ln in range(sel[0].get_line(), sel[1].get_line() + 1):
                active.add(ln)
        return active

    # -- decoration -------------------------------------------------------

    def _on_lang(self, *_):
        self._fence_in = []      # language changed: caches invalid
        self._dirty = 0
        self._schedule()

    def _on_edit(self, _buf, it, *_):
        # it == location (insert-text) or range start (delete-range), both
        # the earliest line this edit touches. min() coalesces a burst.
        ln = it.get_line()
        self._dirty = ln if self._dirty is None else min(self._dirty, ln)
        self._schedule()

    def _retag_range(self, buf, first_line, decos):
        i0 = buf.get_iter_at_line(first_line)
        end = buf.get_end_iter()
        for name in _TAGS:
            buf.remove_tag_by_name(name, i0, end)
        for d in decos:
            buf.apply_tag_by_name(
                d.tag, buf.get_iter_at_offset(d.start),
                buf.get_iter_at_offset(d.end))

    def _redecorate(self):
        buf = self._buf
        if buf is None:
            return
        if not self._enabled():
            s, e = buf.get_bounds()
            for name in _TAGS:
                buf.remove_tag_by_name(name, s, e)
            self._fence_in = []
            return
        s, e = buf.get_bounds()
        text = buf.get_text(s, e, True)
        nlines = buf.get_line_count()
        active = self._active_lines()

        # Decide the first line to re-plan. Cursor-only moves (_dirty None)
        # still need reveal/hide updates, but those are cheap; for
        # correctness with bounded cost, re-plan from the smaller of
        # (dirty line, 0 if cache stale).
        if not self._fence_in or len(self._fence_in) != nlines:
            first = 0
            in_fence = False
        elif self._dirty is not None:
            first = self._dirty
            in_fence = self._fence_in[first]
        else:
            # cursor move, no dirty line: full re-plan (active set changed)
            first = 0
            in_fence = False

        decos, fence_tail = plan_from(text, first, in_fence, active)
        self._fence_in = (self._fence_in[:first] + fence_tail
                          if first else fence_tail)
        self._dirty = None
        self._retag_range(buf, first, decos)
