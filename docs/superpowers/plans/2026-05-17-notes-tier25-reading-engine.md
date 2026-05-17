# Tier 2.5 Reading Engine (Plan 2a) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** In-place "Live Preview" Markdown rendering on gedit's real editable buffer — scaled headings, styled bold/italic/code/links/tags, markup hidden except on the cursor/selection line(s).

**Architecture:** A pure, gi-free planner (`notes/core/decorate.py`) turns document text + the set of "active" (reveal) line numbers into a list of `Deco(tag, start, end)` instructions at absolute character offsets. A thin `Gedit.ViewActivatable` adapter (`notes/view.py`) maps those to `GtkTextTag`s on the buffer, debounced, gated to Markdown files under the vault. All decision logic is unit-tested headlessly (spec §11); only the irreducible GTK plumbing is manual-smoke.

**Tech Stack:** Python 3, libpeas `python3` loader, GTK3 + gedit's private GtkSource-300 fork, Pango (text attrs), pytest (headless core).

**Scope:** This plan = the reading/decoration engine only. **Deferred to later plans:** `[[` completion provider + Ctrl-click navigation/auto-create (Plan 2b); inline image rendering (Plan 2c). Image and `code_fence` spans are intentionally left undecorated here.

---

## Environment (READ FIRST)

The host exports a global `PYTHONPATH=/usr/lib/python3/dist-packages` that shadows the venv (breaks pytest/pluggy) and a plain venv has no `gi`. **Every** test/python command in this plan MUST be run, from the repo/worktree root, as:

```
env -u PYTHONPATH .venv/bin/python -m pytest <args>
```

If the venv is missing or `gi` is unimportable, rebuild it:

```
python3 -m venv --system-site-packages .venv && env -u PYTHONPATH .venv/bin/python -m pip install --upgrade pip pytest
```

`--system-site-packages` exposes the system PyGObject (`gi`) while the venv's own `pytest`/`pluggy` still win; `-u PYTHONPATH` stops the system shadowing. Symptom of getting this wrong: `pluggy`/`HookspecMarker` errors or `ModuleNotFoundError: gi`.

The core modules in this plan (`notes/core/decorate.py`) import **no `gi`** and are fully headless-testable. `notes/view.py` imports `gi`/`Gedit` and is verified by the manual gedit smoke checklist in Task 8 (it cannot be imported headless — `Gedit` only exists inside gedit's embedded interpreter).

## Established facts from the decoration spike (do not re-litigate)

The risk-gate spike (branch `spike/decoration`, `SPIKE.md`) proved against gedit 46.2 / GtkSource-300:

1. **Activation/language race (MUST handle):** `Gedit.ViewActivatable.do_activate()` fires *before* gedit assigns the buffer language; `buffer.get_language()` is `None` at activate. Wire signals **unconditionally** at activate and (re)gate + (re)decorate on `notify::language`. Never gate setup on the language at activate time.
2. `tag.set_priority(table.get_size() - 1)` after `create_tag` makes our tags win for scale/weight/`invisible` while gedit's syntax highlighter keeps coloring (headings stay green, fenced code stays colored).
3. `Gtk.TextTag(invisible=True)` hides text and the view reflows; removing the `hidden` tag from a line reveals its markup. Editing on a revealed line is normal.
4. `do_deactivate` that disconnects handlers and removes our tags leaves the buffer pristine with no traceback.

## Foundation APIs this plan builds on (already implemented & tested)

- `notes.core.mdparse.parse_spans(text) -> list[Span]`. `Span(kind, start, end, data)`, absolute char offsets, `start` inclusive / `end` exclusive. Relevant kinds & data:
  - `heading`: span covers the whole line; `data={"level": int, "text_start": int}` where `text_start` is the absolute offset of the first heading-text char (i.e. just after `### `).
  - `bold` (`**x**`), `italic` (`*x*` or `_x_`), `code_inline` (`` `x` ``): span covers the full delimited run; `data={}`.
  - `wikilink` (`[[T|a]]`), `embed` (`![[T]]`): `data={"target","heading","alias"}`.
  - `tag` (`#name`): span covers `#name`; `data={"name": str}`.
  - `image` (`![alt](src)`): `data={"alt","src"}`.
  - `code_fence`: every fence delimiter line **and** every line inside a fence.
- Inline spans never cross a newline; `heading`/`code_fence` are whole single lines. So a span's line = `text[:span.start].count("\n")`.
- `notes.config.load() -> dict` (gi-free, importable anywhere) with key `vault_path` (string, may be `""`).
- The stub being replaced — `notes/view.py`:

```python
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
```

`notes/__init__.py` already imports `NotesViewActivatable` (guarded). No manifest/installer change needed — `notes.plugin` already declares the view activatable.

## File Structure

- **Create `notes/core/decorate.py`** — pure planner. One responsibility: `Span` list → `Deco` list given active lines. No `gi`. ~70 lines.
- **Create `tests/test_decorate.py`** — headless unit tests, exact-offset asserts (mirrors `tests/test_mdparse_heading.py` style).
- **Modify `notes/view.py`** — replace the stub body with the thin adapter. Imports `gi`, `notes.core.mdparse`, `notes.core.decorate`, `notes.config`. ~120 lines.
- No other files change.

## Decoration semantics (the single source of truth for Task 1–6)

For each `Span s` from `parse_spans(text)`, let `line = text[:s.start].count("\n")` and `active = line in active_lines`. Emit:

| `s.kind` | style `Deco` (always) | `hidden` `Deco`s (only if **not** active) |
|---|---|---|
| `heading` | `("h{level}", s.start, s.end)` | `("hidden", s.start, s.data["text_start"])` |
| `bold` | `("bold", s.start, s.end)` | `(s.start, s.start+2)`, `(s.end-2, s.end)` |
| `italic` | `("italic", s.start, s.end)` | `(s.start, s.start+1)`, `(s.end-1, s.end)` |
| `code_inline` | `("code", s.start, s.end)` | `(s.start, s.start+1)`, `(s.end-1, s.end)` |
| `wikilink` | `("link", s.start, s.end)` | `(s.start, s.start+2)`, `(s.end-2, s.end)` |
| `embed` | `("link", s.start, s.end)` | `(s.start, s.start+3)`, `(s.end-2, s.end)` |
| `tag` | `("tag", s.start, s.end)` | `(s.start, s.start+1)` |
| `image` | *(nothing — Plan 2c)* | — |
| `code_fence` | *(nothing — highlighter colours it)* | — |

`hidden` `Deco`s use tag name `"hidden"`. Style and `hidden` ranges deliberately overlap (the spike proved overlapping tags compose: style applies to the whole run, `hidden` just removes the delimiters from view). Output order: append the style `Deco` first, then its `hidden` `Deco`s, iterating spans in `parse_spans` order.

---

## Task 1: Pure planner skeleton + headings

**Files:**
- Create: `notes/core/decorate.py`
- Test: `tests/test_decorate.py`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_decorate.py
from notes.core.decorate import Deco, plan


def test_heading_inactive_styles_line_and_hides_prefix():
    # "# Hi" -> h1 over whole line; "# " (offsets 0..2) hidden.
    assert plan("# Hi", set()) == [Deco("h1", 0, 4), Deco("hidden", 0, 2)]


def test_heading_active_line_reveals_prefix():
    assert plan("# Hi", {0}) == [Deco("h1", 0, 4)]


def test_heading_level_and_second_line_offsets():
    text = "# A\n### Bee"
    # line 0 inactive: h1 0..3 + hidden 0..2
    # line 1 active:   h3 4..11 (text_start = 4 + len("### ") = 8), no hidden
    assert plan(text, {1}) == [
        Deco("h1", 0, 3),
        Deco("hidden", 0, 2),
        Deco("h3", 4, 11),
    ]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'notes.core.decorate'`

- [ ] **Step 3: Write minimal implementation**

```python
# notes/core/decorate.py
"""Pure decoration planner. No gi imports. Character offsets throughout.

Turns document text + the set of "active" (reveal) line numbers into an
ordered list of Deco(tag, start, end) instructions. The view adapter maps
these to GtkTextTags. Pure so it is headlessly unit-testable (spec §11)."""
from dataclasses import dataclass

from . import mdparse


@dataclass(frozen=True)
class Deco:
    tag: str    # h1..h6 | bold | italic | code | link | tag | hidden
    start: int  # inclusive character offset
    end: int    # exclusive character offset


def _line_of(text, offset):
    return text.count("\n", 0, offset)


def plan(text, active_lines):
    """text + set[int] active line numbers -> list[Deco]."""
    out = []
    for s in mdparse.parse_spans(text):
        active = _line_of(text, s.start) in active_lines
        if s.kind == "heading":
            out.append(Deco(f"h{s.data['level']}", s.start, s.end))
            if not active:
                out.append(Deco("hidden", s.start, s.data["text_start"]))
    return out
```

- [ ] **Step 4: Run test to verify it passes**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (3 passed)

- [ ] **Step 5: Commit**

```bash
git add notes/core/decorate.py tests/test_decorate.py
git commit -m "decorate: pure planner skeleton + heading decoration"
```

---

## Task 2: Bold and italic

**Files:**
- Modify: `notes/core/decorate.py`
- Test: `tests/test_decorate.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
def test_bold_inactive_hides_both_double_stars():
    # "a **b** c": bold span at 2..7 ("**b**")
    assert plan("a **b** c", set()) == [
        Deco("bold", 2, 7),
        Deco("hidden", 2, 4),
        Deco("hidden", 5, 7),
    ]


def test_bold_active_keeps_stars_visible():
    assert plan("a **b** c", {0}) == [Deco("bold", 2, 7)]


def test_italic_star_and_underscore_hide_single_delimiter():
    # "_i_" span 0..3
    assert plan("_i_", set()) == [
        Deco("italic", 0, 3),
        Deco("hidden", 0, 1),
        Deco("hidden", 2, 3),
    ]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: FAIL — bold/italic assertions fail (planner only handles headings)

- [ ] **Step 3: Write minimal implementation**

Add to the `for s in ...` loop in `notes/core/decorate.py`, after the `heading` branch:

```python
        elif s.kind in ("bold", "italic", "code_inline"):
            style = {"bold": "bold", "italic": "italic",
                     "code_inline": "code"}[s.kind]
            out.append(Deco(style, s.start, s.end))
            if not active:
                d = 2 if s.kind == "bold" else 1
                out.append(Deco("hidden", s.start, s.start + d))
                out.append(Deco("hidden", s.end - d, s.end))
```

(`code_inline` is wired here too; Task 3 only adds its tests.)

- [ ] **Step 4: Run test to verify it passes**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (6 passed)

- [ ] **Step 5: Commit**

```bash
git add notes/core/decorate.py tests/test_decorate.py
git commit -m "decorate: bold + italic (single/double delimiter hiding)"
```

---

## Task 3: Inline code

**Files:**
- Test: `tests/test_decorate.py` (implementation already added in Task 2)

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
def test_inline_code_hides_single_backticks():
    # "`x`" span 0..3
    assert plan("`x`", set()) == [
        Deco("code", 0, 3),
        Deco("hidden", 0, 1),
        Deco("hidden", 2, 3),
    ]


def test_inline_code_active_reveals_backticks():
    assert plan("`x`", {0}) == [Deco("code", 0, 3)]
```

- [ ] **Step 2: Run test to verify it passes immediately**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (8 passed) — Task 2 already implemented `code_inline`. This task pins the behaviour with explicit tests (regression guard per project conventions).

- [ ] **Step 3: Commit**

```bash
git add tests/test_decorate.py
git commit -m "decorate: pin inline-code decoration with tests"
```

---

## Task 4: Tags

**Files:**
- Modify: `notes/core/decorate.py`
- Test: `tests/test_decorate.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
def test_tag_inactive_hides_only_the_hash():
    # "see #project here": tag span covers "#project" at 4..12
    assert plan("see #project here", set()) == [
        Deco("tag", 4, 12),
        Deco("hidden", 4, 5),
    ]


def test_tag_active_keeps_hash():
    assert plan("see #project here", {0}) == [Deco("tag", 4, 12)]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: FAIL — tag span produces no `Deco`s yet

- [ ] **Step 3: Write minimal implementation**

Add after the `bold/italic/code_inline` branch in `notes/core/decorate.py`:

```python
        elif s.kind == "tag":
            out.append(Deco("tag", s.start, s.end))
            if not active:
                out.append(Deco("hidden", s.start, s.start + 1))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (10 passed)

- [ ] **Step 5: Commit**

```bash
git add notes/core/decorate.py tests/test_decorate.py
git commit -m "decorate: tag styling + hide leading hash"
```

---

## Task 5: Wikilinks and embeds

**Files:**
- Modify: `notes/core/decorate.py`
- Test: `tests/test_decorate.py`

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
def test_wikilink_inactive_hides_double_brackets():
    # "[[Note]]" span 0..8
    assert plan("[[Note]]", set()) == [
        Deco("link", 0, 8),
        Deco("hidden", 0, 2),
        Deco("hidden", 6, 8),
    ]


def test_embed_inactive_hides_bang_brackets_and_close():
    # "![[Note]]" span 0..9 ; opening "![[" = 3 chars, closing "]]" = 2
    assert plan("![[Note]]", set()) == [
        Deco("link", 0, 9),
        Deco("hidden", 0, 3),
        Deco("hidden", 7, 9),
    ]


def test_wikilink_active_reveals_brackets():
    assert plan("[[Note]]", {0}) == [Deco("link", 0, 8)]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: FAIL — wikilink/embed produce no `Deco`s yet

- [ ] **Step 3: Write minimal implementation**

Add after the `tag` branch in `notes/core/decorate.py`:

```python
        elif s.kind in ("wikilink", "embed"):
            out.append(Deco("link", s.start, s.end))
            if not active:
                head = 3 if s.kind == "embed" else 2
                out.append(Deco("hidden", s.start, s.start + head))
                out.append(Deco("hidden", s.end - 2, s.end))
```

- [ ] **Step 4: Run test to verify it passes**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (13 passed)

- [ ] **Step 5: Commit**

```bash
git add notes/core/decorate.py tests/test_decorate.py
git commit -m "decorate: wikilink + embed bracket hiding"
```

---

## Task 6: Fenced code and images are left undecorated

**Files:**
- Test: `tests/test_decorate.py` (no implementation change — the planner already ignores unhandled kinds)

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
def test_fenced_code_block_gets_no_decorations():
    text = "```\n# not a heading\n**not bold**\n```"
    assert plan(text, set()) == []


def test_image_span_is_not_decorated_here():
    # image rendering is Plan 2c; planner must emit nothing for it
    assert plan("![alt](pic.png)", set()) == []


def test_text_after_closing_fence_decorates_again():
    text = "```\ncode\n```\n# Real"
    # only the heading on line 3 is decorated; line 3 inactive
    assert plan(text, set()) == [Deco("h1", 13, 19), Deco("hidden", 13, 15)]
```

- [ ] **Step 2: Run test to verify it passes immediately**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (16 passed) — `parse_spans` emits `code_fence`/`image` spans which the planner's `if/elif` chain ignores by design. These tests lock that contract (a future `elif` must not accidentally decorate fences).

- [ ] **Step 3: Run the whole suite (regression gate, per project conventions)**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest -q`
Expected: PASS — all foundation tests (37) plus the new `test_decorate.py` (16) green.

- [ ] **Step 4: Commit**

```bash
git add tests/test_decorate.py
git commit -m "decorate: pin fenced-code/image as undecorated"
```

---

## Task 7: View adapter — tag table, race-safe wiring, gating, full redecorate, teardown

**Files:**
- Modify: `notes/view.py` (replace entire file contents)

This is GTK glue that cannot be imported headless (`Gedit` exists only inside gedit). It is verified by the manual smoke checklist in Task 8. The code below folds in the spike's proven mechanics (top tag priority, `notify::language` race fix, 40 ms debounce, reveal via removing `hidden`, pristine teardown) and adds the Markdown-AND-under-vault gate.

- [ ] **Step 1: Replace `notes/view.py` with the adapter**

```python
"""Tier 2.5 reading engine — thin GTK adapter over notes.core.decorate.

Maps the pure planner's Deco list onto GtkTextTags on the live buffer.
Gated to Markdown documents under the configured vault. All decision
logic lives in notes.core.decorate (headless-tested); this file is the
irreducible gedit plumbing, verified by the Task 8 smoke checklist."""
import os

from gi.repository import GLib, GObject, Gedit, Pango

from . import config
from .core import decorate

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

    # -- libpeas lifecycle ------------------------------------------------

    def do_activate(self):
        buf = self.view.get_buffer()
        self._buf = buf

        table = buf.get_tag_table()
        for name, props in _TAGS.items():
            if table.lookup(name) is None:
                tag = buf.create_tag(name, **props)
                tag.set_priority(table.get_size() - 1)

        # Wire UNCONDITIONALLY (spike fact 1: language is None at activate).
        self._handlers = [
            buf.connect("changed", self._schedule),
            buf.connect("notify::cursor-position", self._schedule),
            buf.connect("notify::language", self._schedule),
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
        gfile = buf.get_file().get_location()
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

    def _redecorate(self):
        buf = self._buf
        if buf is None:
            return
        start, end = buf.get_bounds()
        for name in _TAGS:  # full reset (incremental path: Task 8)
            buf.remove_tag_by_name(name, start, end)
        if not self._enabled():
            return
        text = buf.get_text(start, end, True)
        for d in decorate.plan(text, self._active_lines()):
            i0 = buf.get_iter_at_offset(d.start)
            i1 = buf.get_iter_at_offset(d.end)
            buf.apply_tag_by_name(d.tag, i0, i1)
```

- [ ] **Step 2: Byte-compile to catch syntax errors (the only headless check possible)**

Run: `env -u PYTHONPATH .venv/bin/python -m py_compile notes/view.py`
Expected: no output, exit 0.

- [ ] **Step 3: Confirm the guarded headless import still degrades cleanly**

Run: `env -u PYTHONPATH .venv/bin/python -c "import notes; print('ok')"`
Expected: prints `ok` (the `notes/__init__.py` guard swallows the `Gedit` `ValueError`; `notes.view` is not imported headless).

- [ ] **Step 4: Run the full headless suite (nothing should regress)**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest -q`
Expected: PASS — 53 tests (37 foundation + 16 decorate), unchanged by this GTK-only edit.

- [ ] **Step 5: Commit**

```bash
git add notes/view.py
git commit -m "view: Tier 2.5 reading-engine adapter (full redecorate)"
```

---

## Task 8: Manual gedit smoke + incremental decoration (performance)

The engine is now functionally complete with full-buffer redraw (proven adequate for normal notes by the spike). This task (a) verifies it in real gedit, then (b) replaces full redraw with the spec §8 strictly-incremental path so large notes stay responsive.

**Files:**
- Create: `notes/core/decorate.py` additions (pure incremental helper) + `tests/test_decorate.py` additions
- Modify: `notes/view.py` (use the incremental helper)

### 8a. Manual smoke (do this BEFORE the incremental change)

- [ ] **Step 1: Install and configure**

```bash
./install.sh
mkdir -p ~/vault && printf '# Title\n\nSome **bold** and *italic* and `code`.\nA [[Link]] and a #tag here.\n\n```\n# not a heading\n```\n' > ~/vault/note.md
mkdir -p ~/.config/gedit-notes
printf '{"vault_path": "%s"}\n' "$HOME/vault" > ~/.config/gedit-notes/config.json
```

- [ ] **Step 2: Run gedit from a terminal and verify**

Run: `killall gedit 2>/dev/null; sleep 1; gedit ~/vault/note.md`

Verify (record PASS/FAIL for each; any FAIL ⇒ stop and report):
1. Heading line shows large bold "Title" with `# ` hidden (caret elsewhere).
2. `**bold**` heavier, `*italic*` slanted, `` `code` `` monospace; their delimiters hidden when the caret is on another line.
3. `[[Link]]` shown as a coloured/underlined `Link` (brackets hidden); `#tag` coloured with the leading `#` hidden.
4. Click into a decorated line → that line's markers reappear; leaving re-hides. Selecting across lines reveals every touched line.
5. Editing on a revealed line (e.g. between the `**`) behaves normally — caret lands where expected.
6. The fenced block shows literal ```` ``` ```` and `# not a heading` (no scaling), still syntax-coloured.
7. A non-vault file (open `/tmp/x.md` outside `~/vault`) and a non-Markdown file get **no** decoration.
8. Disable the plugin in Preferences → Plugins → buffer returns to literal text, no leftover styling, no traceback in the terminal.

- [ ] **Step 3: Record the smoke result**

If all 8 pass, proceed to 8b. If any fail, report the failure with terminal output before continuing (the pure planner is unit-tested, so a failure here is in the adapter — Task 7 — or a spec-semantics gap).

### 8b. Incremental decoration (pure helper + adapter wiring)

Full redraw re-tags the whole buffer on every keystroke. Spec §8 requires re-decorating only the changed line(s) plus a forward fence-state fixup. The fence-state caveat: typing ```` ``` ```` can flip every following line's fenced-ness, so the pure helper must report, per line, the fence state *entering* it; the adapter re-tags from the first changed line until that state re-converges with the previous cache.

- [ ] **Step 1: Write the failing test**

```python
# append to tests/test_decorate.py
from notes.core.decorate import plan_from


def test_plan_from_reports_entering_fence_state_per_line():
    text = "# A\n```\ncode\n```\n# B"
    decos, fence_in = plan_from(text, 0, False, set())
    # entering-fence flag for lines 0..4
    assert fence_in == [False, False, True, True, False]
    # both headings decorated (inactive), fence lines untouched
    assert Deco("h1", 0, 3) in decos
    assert Deco("h1", 17, 20) in decos
    assert all(d.tag != "hidden" or d.start != 4 for d in decos)


def test_plan_from_starting_midway_uses_incoming_fence_state():
    text = "x\ncode inside\n```\n# After"
    # resume at line 1 already inside a fence. plan_from returns entries
    # ONLY for the lines it parsed (start_line..end) = lines 1,2,3 -> 3
    # entries. line 1 is inside the fence, line 2 closes it, line 3 is a
    # heading at absolute offset 18 ("# After", span 18..25).
    decos, fence_in = plan_from(text, 1, True, set())
    assert fence_in == [True, True, False]
    assert Deco("h1", 18, 25) in decos
```

- [ ] **Step 2: Run test to verify it fails**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -k plan_from -v`
Expected: FAIL — `ImportError: cannot import name 'plan_from'`

- [ ] **Step 3: Implement `plan_from` in `notes/core/decorate.py`**

Add (keep the existing `plan`; refactor its per-span emit into a shared helper):

```python
def _emit(out, s, active):
    if s.kind == "heading":
        out.append(Deco(f"h{s.data['level']}", s.start, s.end))
        if not active:
            out.append(Deco("hidden", s.start, s.data["text_start"]))
    elif s.kind in ("bold", "italic", "code_inline"):
        style = {"bold": "bold", "italic": "italic",
                 "code_inline": "code"}[s.kind]
        out.append(Deco(style, s.start, s.end))
        if not active:
            d = 2 if s.kind == "bold" else 1
            out.append(Deco("hidden", s.start, s.start + d))
            out.append(Deco("hidden", s.end - d, s.end))
    elif s.kind == "tag":
        out.append(Deco("tag", s.start, s.end))
        if not active:
            out.append(Deco("hidden", s.start, s.start + 1))
    elif s.kind in ("wikilink", "embed"):
        out.append(Deco("link", s.start, s.end))
        if not active:
            head = 3 if s.kind == "embed" else 2
            out.append(Deco("hidden", s.start, s.start + head))
            out.append(Deco("hidden", s.end - 2, s.end))


def plan(text, active_lines):
    out = []
    for s in mdparse.parse_spans(text):
        _emit(out, s, _line_of(text, s.start) in active_lines)
    return out


def plan_from(text, start_line, in_fence, active_lines):
    """Re-plan from start_line to end of text. Returns
    (list[Deco], fence_in) where fence_in[i] is the fence state ENTERING
    absolute line i for i in [start_line, last_line]. Lines before
    start_line are not parsed (caller keeps their cached decos/state)."""
    lines = text.split("\n")
    offset = sum(len(l) + 1 for l in lines[:start_line])
    out, fence_in, cur = [], [], in_fence
    for idx in range(start_line, len(lines)):
        fence_in.append(cur)
        line = lines[idx]
        spans, cur = mdparse.parse_line_spans(line, offset, cur)
        for s in spans:
            _emit(out, s, idx in active_lines)
        offset += len(line) + 1
    return out, fence_in
```

(`_emit`/`plan` are a DRY refactor of Tasks 1–5; the existing `plan` tests must still pass unchanged.)

- [ ] **Step 4: Run tests to verify they pass**

Run: `env -u PYTHONPATH .venv/bin/python -m pytest tests/test_decorate.py -v`
Expected: PASS (20 passed — 18 existing decorate tests + 2 new `plan_from` tests; the `_emit` refactor MUST keep all 18 existing `plan` tests green — behaviour-preserving)

- [ ] **Step 5: Wire incremental redraw into `notes/view.py`**

Add a per-line fence cache and use `plan_from` from the first changed line to the convergence point. Replace the `_redecorate` method and add `__init__` state + a pre-edit handler that records the first dirty line. Pre-edit signals (`insert-text`, `delete-range`) are used instead of the post-edit `changed` signal to capture the TRUE earliest modified line: for multi-line same-line-count replacements spanning a fenced-code boundary, the post-edit `changed` handler reads the insert mark after the edit and can point past the first modified line, causing `self._fence_in[_dirty]` to return a stale fence state and producing wrong decoration or a corrupted cache; pre-edit signals deliver the iter before the change, making `it.get_line()` provably correct.

In `__init__`, add: `self._fence_in = []` and `self._dirty = None`.

Replace the three `buf.connect(...)` lines in `do_activate` with:

```python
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
```

Add these methods (and delete the old `_redecorate`):

```python
    def _on_lang(self, *_):
        self._fence_in = []      # language changed: caches invalid
        self._dirty = 0
        self._schedule()

    def _on_edit(self, buf, it, *_):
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
        # still need reveal/hide on the lines the caret left/entered, but
        # those are cheap; for correctness with bounded cost, re-plan from
        # the smaller of (dirty line, 0 if cache stale).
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
```

Update the import line to include `plan_from`:

```python
from .core.decorate import plan, plan_from  # noqa: F401  (plan kept for parity)
```

(Replace `from .core import decorate` and the `decorate.plan(...)` call site accordingly: this task removes the old `_redecorate` that used `decorate.plan`.)

- [ ] **Step 6: Byte-compile and run the full suite**

Run: `env -u PYTHONPATH .venv/bin/python -m py_compile notes/view.py && env -u PYTHONPATH .venv/bin/python -m pytest -q`
Expected: `py_compile` clean; pytest PASS (55 + 2 = 57 total: 37 foundation + 20 decorate). The view.py wiring changes no test counts.

- [ ] **Step 7: Re-run the Task 8a smoke checklist**

Run: `killall gedit 2>/dev/null; sleep 1; gedit ~/vault/note.md`
Expected: identical behaviour to 8a (all 8 checks), now with incremental redraw. Additionally verify: paste a fenced block at the top of a long note and confirm following lines below it become/stay fenced correctly (fence-fixup propagation), and that typing in a large note feels responsive.

- [ ] **Step 8: Commit**

```bash
git add notes/core/decorate.py notes/view.py tests/test_decorate.py
git commit -m "decorate/view: strictly-incremental redraw with fence fixup"
```

---

## Self-Review

**1. Spec coverage (spec §8 + §10 + §11):**
- §8 tag table (h1–h6 scale+weight, bold, italic, code, link, tag, hidden=invisible) → `_TAGS` in Task 7. `image-anchor` → deferred to Plan 2c (declared in Scope).
- §8 our tags above the highlighter → `set_priority` Task 7 (spike fact 2).
- §8 strictly incremental: changed line(s) + forward fence fixup + ~40 ms debounce → Task 8b + `_schedule` (40 ms) Task 7.
- §8 reveal-on-active-line incl. multi-line selection → `_active_lines` Task 7, reveal logic Tasks 1–5, tests assert active vs inactive.
- §8 "continue editing in whichever view" (decoration on the real buffer) → inherent; smoke check 5.
- §8 `do_deactivate` reverses tags + handlers → Task 7 `do_deactivate`; smoke check 8 (spike fact 4).
- §8 inline images / `[[` completion / Ctrl-click → **explicitly deferred** to Plans 2c/2b (Scope section). Not gaps — scope boundaries.
- §10 parser total / per-span failure no exception → `parse_spans` is total (foundation); planner only indexes `data` keys guaranteed by `mdparse` for that kind; offsets come from the parser. §10 character-offset discipline → planner and adapter use absolute char offsets end-to-end (`get_iter_at_offset`, `text.count("\n", 0, off)`).
- §11 headless pytest over `notes.core.*` only → `decorate.py` is gi-free, `test_decorate.py` headless; adapter is smoke-tested (Task 8). Full-suite regression gate run in Tasks 6 and 7.

**2. Placeholder scan:** No TBD/“handle edge cases”/“similar to Task N”. Every code step has complete code; every test step has concrete asserts with computed offsets; every command has expected output.

**3. Type/name consistency:** `Deco(tag,start,end)` used identically in Tasks 1–8. `plan(text, active_lines)` and `plan_from(text, start_line, in_fence, active_lines)` signatures stable. `_emit` introduced in Task 8 is a behaviour-preserving DRY refactor of Tasks 1–5 (existing tests must still pass — Step 4 verifies). Tag names in `_TAGS` (Task 7) exactly match the tag strings emitted by the planner (`h1..h6`, `bold`, `italic`, `code`, `link`, `tag`, `hidden`). `mdparse.Span.data` keys used (`level`, `text_start`) match the foundation implementation.

**Note for the executor:** Task 8 Step 5 changes `view.py`'s import and removes the Task 7 `_redecorate`; apply the whole step as written rather than diffing against Task 7 line numbers. The carry-forward `IndexService.flush()`-after-`stop()` refinement is **not** in this plan's scope (no `IndexService` use here) — it belongs to Plan 2b where the index is first consumed.

---

## Execution Handoff

(Provided by the controller after the user picks an execution mode.)
