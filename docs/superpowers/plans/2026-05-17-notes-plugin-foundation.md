# Notes Plugin — Foundation Implementation Plan (Plan 1 of 3)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the headless-testable pure core, JSON config, a gedit plugin skeleton that loads cleanly, and a working vault index — everything up to (not including) the Tier 2.5 decoration spike.

**Architecture:** Approach B from the spec. Pure logic in `notes/core/` with **zero `gi` imports**, exercised by headless pytest. A guarded `notes/__init__.py` exposes the libpeas `*Activatable` classes only when the `Gedit` typelib is present, so the same tree is both gedit-loadable and pytest-friendly. `IndexService` (GObject/Gio/GLib only — no `Gedit`/`Gtk`) builds a `VaultModel` and is also headless-testable via a synchronous scan entry point.

**Tech Stack:** Python 3.12, PyGObject (`gi`), gedit 46.2 libpeas python3 loader, GTK3, pytest.

**Reference spec:** `docs/superpowers/specs/2026-05-17-gedit-notes-plugin-design.md`

---

## Environment (READ FIRST)

This machine exports a global `PYTHONPATH=/usr/lib/python3/dist-packages`,
which prepends old system packages onto any venv and breaks `pytest`. A
project venv exists at `.venv/` (git-ignored).

The venv MUST be created with `--system-site-packages` so that `gi`
(PyGObject, system-only) is importable for the `IndexService` tests
(Task 12+). venv-local packages still win because a `--system-site-packages`
venv places its own site-packages ahead of the system ones on `sys.path`;
combined with `env -u PYTHONPATH` this keeps venv `pytest`/`pluggy` (new)
shadowing the old system copies while `gi` resolves from the system. To
rebuild: `python3 -m venv --system-site-packages .venv && env -u PYTHONPATH
.venv/bin/python -m pip install --upgrade pip pytest`.

**Canonical commands — use these exactly. Run from the worktree root:**

- Run tests: `env -u PYTHONPATH .venv/bin/python -m pytest <args>`
- Run any project Python: `env -u PYTHONPATH .venv/bin/python <args>`

Wherever a task step below says `pytest ...`, run it as
`env -u PYTHONPATH .venv/bin/python -m pytest ...`. Never invoke a bare
`pytest` or system `python3` for this project.

---

## File Structure

| File | Responsibility |
|---|---|
| `pyproject.toml` | pytest config; project root on pythonpath |
| `tests/conftest.py` | isolate config HOME; shared fixtures |
| `notes/__init__.py` | **guarded** libpeas entry point (exports activatables only if `Gedit` importable) |
| `notes/core/__init__.py` | empty package marker |
| `notes/core/mdparse.py` | `Span`, `parse_line_spans`, `parse_spans` — pure |
| `notes/core/vault.py` | `NoteMeta`, `VaultModel` (`resolve`/`backlinks`/`tags`) — pure |
| `notes/core/fuzzy.py` | `rank` — pure subsequence scorer |
| `notes/config.py` | JSON config load/save (`os`/`json` only, no `gi`) |
| `notes/index/__init__.py` | empty package marker |
| `notes/index/service.py` | `IndexService` (GObject/Gio/GLib only) |
| `notes/app.py` | `NotesAppActivatable` (owns IndexService) |
| `notes/window.py` | `NotesWindowActivatable` (skeleton; wires save→reindex) |
| `notes/view.py` | `NotesViewActivatable` (skeleton no-op) |
| `notes.plugin` | libpeas manifest |
| `install.sh` | symlink manifest + package into `~/.local/share/gedit/plugins/` |

---

### Task 1: Project scaffolding + headless-import guarantee

**Files:**
- Create: `pyproject.toml`
- Create: `tests/conftest.py`
- Create: `notes/__init__.py`
- Create: `notes/core/__init__.py`
- Create: `tests/test_headless_import.py`

- [ ] **Step 1: Create working branch**

```bash
git checkout -b feat/notes-foundation
```

- [ ] **Step 2: Write `pyproject.toml`**

```toml
[tool.pytest.ini_options]
pythonpath = ["."]
testpaths = ["tests"]
```

- [ ] **Step 3: Create empty package marker**

`notes/core/__init__.py`:

```python
```

(empty file)

- [ ] **Step 4: Write the guarded entry point** `notes/__init__.py`

```python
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
```

- [ ] **Step 5: Write the failing test** `tests/test_headless_import.py`

```python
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
```

- [ ] **Step 6: Run test to verify it fails**

Run: `pytest tests/test_headless_import.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'notes.core'` (package files not all present yet) OR import error from missing `tests/conftest.py`.

- [ ] **Step 7: Write `tests/conftest.py`**

```python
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
```

- [ ] **Step 8: Run test to verify it passes**

Run: `pytest tests/test_headless_import.py -v`
Expected: PASS

- [ ] **Step 9: Commit**

```bash
git add pyproject.toml tests/conftest.py tests/test_headless_import.py notes/__init__.py notes/core/__init__.py
git commit -m "Scaffold project: guarded entry point + headless test harness"
```

---

### Task 2: mdparse — Span model + fenced code

**Files:**
- Create: `notes/core/mdparse.py`
- Create: `tests/test_mdparse_fence.py`

- [ ] **Step 1: Write the failing test** `tests/test_mdparse_fence.py`

```python
from notes.core.mdparse import Span, parse_line_spans


def test_fence_line_is_code_fence_and_toggles_state():
    spans, in_fence = parse_line_spans("```python", 0, False)
    assert spans == [Span("code_fence", 0, 9, {})]
    assert in_fence is True


def test_inside_fence_whole_line_is_code_fence():
    spans, in_fence = parse_line_spans("x = [[not a link]]", 100, True)
    assert spans == [Span("code_fence", 100, 118, {})]
    assert in_fence is True


def test_closing_fence_toggles_off():
    spans, in_fence = parse_line_spans("```", 0, True)
    assert spans == [Span("code_fence", 0, 3, {})]
    assert in_fence is False
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mdparse_fence.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'notes.core.mdparse'`

- [ ] **Step 3: Write minimal implementation** `notes/core/mdparse.py`

```python
"""Pure Markdown span parser. No gi imports. Character offsets throughout."""
import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    kind: str   # heading|bold|italic|code_inline|code_fence|wikilink|embed|tag|image
    start: int  # inclusive character offset
    end: int    # exclusive character offset
    data: dict


_FENCE_RE = re.compile(r"^\s*```")


def parse_line_spans(line, line_start, in_fence):
    """Parse one line. Returns (spans, new_in_fence)."""
    if _FENCE_RE.match(line):
        return [Span("code_fence", line_start, line_start + len(line), {})], (
            not in_fence
        )
    if in_fence:
        return [Span("code_fence", line_start, line_start + len(line), {})], in_fence
    return [], in_fence
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mdparse_fence.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/core/mdparse.py tests/test_mdparse_fence.py
git commit -m "mdparse: Span model and fenced code handling"
```

---

### Task 3: mdparse — ATX headings

**Files:**
- Modify: `notes/core/mdparse.py`
- Create: `tests/test_mdparse_heading.py`

- [ ] **Step 1: Write the failing test** `tests/test_mdparse_heading.py`

```python
from notes.core.mdparse import Span, parse_line_spans


def test_h2_span_covers_line_and_records_level_and_text_start():
    line = "## Hello World"
    spans, _ = parse_line_spans(line, 0, False)
    assert spans == [
        Span("heading", 0, 14, {"level": 2, "text_start": 3})
    ]


def test_h1_with_offset():
    spans, _ = parse_line_spans("# Title", 50, False)
    assert spans == [Span("heading", 50, 57, {"level": 1, "text_start": 52})]


def test_seven_hashes_is_not_a_heading():
    spans, _ = parse_line_spans("####### too many", 0, False)
    assert all(s.kind != "heading" for s in spans)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mdparse_heading.py -v`
Expected: FAIL — no `heading` span produced.

- [ ] **Step 3: Add heading handling to `notes/core/mdparse.py`**

Add after `_FENCE_RE`:

```python
_HEADING_RE = re.compile(r"^(#{1,6})([ \t]+)(?=\S)")
```

In `parse_line_spans`, replace the final `return [], in_fence` with:

```python
    m = _HEADING_RE.match(line)
    if m:
        return [
            Span(
                "heading",
                line_start,
                line_start + len(line),
                {"level": len(m.group(1)), "text_start": line_start + m.end(2)},
            )
        ], in_fence
    return [], in_fence
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mdparse_heading.py tests/test_mdparse_fence.py -v`
Expected: PASS (both files)

- [ ] **Step 5: Commit**

```bash
git add notes/core/mdparse.py tests/test_mdparse_heading.py
git commit -m "mdparse: ATX heading spans"
```

---

### Task 4: mdparse — inline scan for wikilinks and embeds

**Files:**
- Modify: `notes/core/mdparse.py`
- Create: `tests/test_mdparse_wikilink.py`

- [ ] **Step 1: Write the failing test** `tests/test_mdparse_wikilink.py`

```python
from notes.core.mdparse import Span, parse_line_spans


def get(spans, kind):
    return [s for s in spans if s.kind == kind]


def test_plain_wikilink():
    spans, _ = parse_line_spans("see [[Note A]] here", 0, False)
    wl = get(spans, "wikilink")
    assert wl == [
        Span("wikilink", 4, 14, {"target": "Note A", "heading": None, "alias": None})
    ]


def test_wikilink_with_alias_and_heading():
    spans, _ = parse_line_spans("[[Target#Sec|Shown]]", 0, False)
    assert get(spans, "wikilink") == [
        Span(
            "wikilink",
            0,
            20,
            {"target": "Target", "heading": "Sec", "alias": "Shown"},
        )
    ]


def test_embed_takes_precedence_over_wikilink():
    spans, _ = parse_line_spans("![[Pic]]", 0, False)
    assert get(spans, "embed") == [
        Span("embed", 0, 8, {"target": "Pic", "heading": None, "alias": None})
    ]
    assert get(spans, "wikilink") == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mdparse_wikilink.py -v`
Expected: FAIL — no `wikilink`/`embed` spans.

- [ ] **Step 3: Add inline scanning to `notes/core/mdparse.py`**

Add module-level inline table and scanner:

```python
_INLINE = [
    ("embed", re.compile(r"!\[\[([^\]|#]+?)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")),
    ("wikilink", re.compile(r"\[\[([^\]|#]+?)(?:#([^\]|]+))?(?:\|([^\]]+))?\]\]")),
]


def _make_span(kind, m, base):
    s, e = base + m.start(), base + m.end()
    if kind in ("wikilink", "embed"):
        return Span(
            kind,
            s,
            e,
            {
                "target": m.group(1).strip(),
                "heading": (m.group(2) or "").strip() or None,
                "alias": (m.group(3) or "").strip() or None,
            },
        )
    return Span(kind, s, e, {})


def _scan_inline(line, line_start):
    spans = []
    i, n = 0, len(line)
    while i < n:
        best = None
        for idx, (kind, rx) in enumerate(_INLINE):
            m = rx.search(line, i)
            if m and (best is None or m.start() < best[0]):
                best = (m.start(), idx, m, kind)
        if best is None:
            break
        _start, _idx, m, kind = best
        bs = 0
        k = m.start() - 1
        while k >= 0 and line[k] == "\\":
            bs += 1
            k -= 1
        if bs % 2 == 1:
            i = m.start() + 1
            continue
        spans.append(_make_span(kind, m, line_start))
        i = m.end()
    return spans
```

Replace the final `return [], in_fence` in `parse_line_spans` with:

```python
    return _scan_inline(line, line_start), in_fence
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mdparse_wikilink.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/core/mdparse.py tests/test_mdparse_wikilink.py
git commit -m "mdparse: wikilink and embed inline scanning"
```

---

### Task 5: mdparse — image, bold, italic, inline code

**Files:**
- Modify: `notes/core/mdparse.py`
- Create: `tests/test_mdparse_inline.py`

- [ ] **Step 1: Write the failing test** `tests/test_mdparse_inline.py`

```python
from notes.core.mdparse import Span, parse_line_spans


def kinds(spans):
    return sorted(s.kind for s in spans)


def test_markdown_image():
    spans, _ = parse_line_spans("![alt text](img/p.png)", 0, False)
    img = [s for s in spans if s.kind == "image"]
    assert img == [
        Span("image", 0, 22, {"alt": "alt text", "src": "img/p.png"})
    ]


def test_bold_beats_italic_at_same_position():
    spans, _ = parse_line_spans("**strong**", 0, False)
    assert kinds(spans) == ["bold"]


def test_italic_underscore_and_inline_code():
    spans, _ = parse_line_spans("_em_ and `code`", 0, False)
    assert kinds(spans) == ["code_inline", "italic"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mdparse_inline.py -v`
Expected: FAIL — only some/no spans of these kinds.

- [ ] **Step 3: Extend `_INLINE` and `_make_span` in `notes/core/mdparse.py`**

Append to `_INLINE` (after the `wikilink` entry, before end of list):

```python
    ("image", re.compile(r"!\[([^\]]*)\]\(([^)\s]+)\)")),
    ("code_inline", re.compile(r"`([^`]+)`")),
    ("bold", re.compile(r"\*\*(.+?)\*\*")),
    ("italic", re.compile(r"\*(.+?)\*|_(.+?)_")),
```

In `_make_span`, before the final `return Span(kind, s, e, {})`, add:

```python
    if kind == "image":
        return Span(kind, s, e, {"alt": m.group(1), "src": m.group(2)})
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_mdparse_inline.py tests/test_mdparse_wikilink.py -v`
Expected: PASS (both)

- [ ] **Step 5: Commit**

```bash
git add notes/core/mdparse.py tests/test_mdparse_inline.py
git commit -m "mdparse: image, bold, italic, inline code"
```

---

### Task 6: mdparse — tags, escape handling, document-level parse_spans

**Files:**
- Modify: `notes/core/mdparse.py`
- Create: `tests/test_mdparse_tags_and_doc.py`

- [ ] **Step 1: Write the failing test** `tests/test_mdparse_tags_and_doc.py`

```python
from notes.core.mdparse import Span, parse_spans


def by_kind(spans, kind):
    return [s for s in spans if s.kind == kind]


def test_tag_recognized_after_space_not_in_heading():
    spans = parse_spans("text #project/sub more")
    assert by_kind(spans, "tag") == [Span("tag", 5, 17, {"name": "project/sub"})]


def test_hash_heading_is_not_a_tag():
    spans = parse_spans("# Heading")
    assert by_kind(spans, "tag") == []
    assert by_kind(spans, "heading")


def test_escaped_wikilink_is_ignored():
    spans = parse_spans(r"not a \[[link]] here")
    assert by_kind(spans, "wikilink") == []


def test_parse_spans_tracks_offsets_and_fence_across_lines():
    text = "# T\n[[A]]\n```\n[[B]]\n```\n[[C]]"
    spans = parse_spans(text)
    wl = [s for s in spans if s.kind == "wikilink"]
    assert [s.data["target"] for s in wl] == ["A", "C"]
    # offset of [[C]]: line5 starts after "# T\n"=4, "[[A]]\n"=6, "```\n"=4,
    # "[[B]]\n"=6, "```\n"=4 -> 24
    assert wl[1].start == 24
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_mdparse_tags_and_doc.py -v`
Expected: FAIL — no `tag` kind / `parse_spans` undefined.

- [ ] **Step 3: Add tag rule and `parse_spans` to `notes/core/mdparse.py`**

Append to `_INLINE` (last entry):

```python
    ("tag", re.compile(r"(?<![^\s])#([A-Za-z0-9_][A-Za-z0-9_/-]*)")),
```

In `_make_span`, before the final fallthrough `return Span(kind, s, e, {})`, add:

```python
    if kind == "tag":
        return Span(kind, s, e, {"name": m.group(1)})
```

Add at end of module:

```python
def parse_spans(text):
    """Parse a whole document. Character offsets are absolute."""
    spans = []
    in_fence = False
    offset = 0
    for line in text.split("\n"):
        line_spans, in_fence = parse_line_spans(line, offset, in_fence)
        spans.extend(line_spans)
        offset += len(line) + 1  # +1 for the '\n' consumed by split
    return spans
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/ -v`
Expected: PASS (entire suite green)

- [ ] **Step 5: Commit**

```bash
git add notes/core/mdparse.py tests/test_mdparse_tags_and_doc.py
git commit -m "mdparse: tags, escape handling, document-level parse_spans"
```

---

### Task 7: vault — NoteMeta + VaultModel basics

**Files:**
- Create: `notes/core/vault.py`
- Create: `tests/test_vault_basic.py`

- [ ] **Step 1: Write the failing test** `tests/test_vault_basic.py`

```python
from notes.core.vault import NoteMeta, VaultModel


def make(path, title="T", links=None, tags=None, mtime=0.0):
    return NoteMeta(path=path, title=title, links=links or [], tags=tags or [],
                    mtime=mtime)


def test_update_and_paths_and_titles():
    v = VaultModel()
    v.update_note(make("/v/a.md", title="Alpha"))
    v.update_note(make("/v/b.md", title="Beta"))
    assert sorted(v.paths()) == ["/v/a.md", "/v/b.md"]
    assert sorted(v.titles()) == [("/v/a.md", "Alpha"), ("/v/b.md", "Beta")]


def test_remove_note_is_idempotent():
    v = VaultModel()
    v.update_note(make("/v/a.md"))
    v.remove_note("/v/a.md")
    v.remove_note("/v/a.md")  # must not raise
    assert v.paths() == []
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_vault_basic.py -v`
Expected: FAIL — `ModuleNotFoundError: notes.core.vault`

- [ ] **Step 3: Write `notes/core/vault.py`**

```python
"""Pure vault model. No gi imports."""
import os
from dataclasses import dataclass, field


@dataclass
class NoteMeta:
    path: str
    title: str
    links: list = field(default_factory=list)  # raw wikilink/embed targets
    tags: list = field(default_factory=list)   # tag names without '#'
    mtime: float = 0.0


def _stem(path):
    return os.path.splitext(os.path.basename(path))[0]


class VaultModel:
    def __init__(self):
        self._notes = {}  # path -> NoteMeta

    def update_note(self, meta):
        self._notes[meta.path] = meta

    def remove_note(self, path):
        self._notes.pop(path, None)

    def paths(self):
        return list(self._notes)

    def titles(self):
        return [(p, m.title) for p, m in self._notes.items()]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_vault_basic.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/core/vault.py tests/test_vault_basic.py
git commit -m "vault: NoteMeta and VaultModel basics"
```

---

### Task 8: vault — resolve()

**Files:**
- Modify: `notes/core/vault.py`
- Create: `tests/test_vault_resolve.py`

- [ ] **Step 1: Write the failing test** `tests/test_vault_resolve.py`

```python
from notes.core.vault import NoteMeta, VaultModel


def v_with(*paths):
    v = VaultModel()
    for p in paths:
        v.update_note(NoteMeta(path=p, title="T"))
    return v


def test_exact_stem_case_sensitive():
    v = v_with("/vault/Note A.md", "/vault/sub/Other.md")
    assert v.resolve("Note A") == "/vault/Note A.md"


def test_case_insensitive_fallback():
    v = v_with("/vault/Note A.md")
    assert v.resolve("note a") == "/vault/Note A.md"


def test_shortest_path_tiebreak():
    v = v_with("/vault/deep/x/Dup.md", "/vault/Dup.md")
    assert v.resolve("Dup") == "/vault/Dup.md"


def test_folder_qualified_suffix_match():
    v = v_with("/vault/sub/Page.md", "/vault/Page.md")
    assert v.resolve("sub/Page") == "/vault/sub/Page.md"


def test_unresolved_returns_none():
    assert v_with("/vault/A.md").resolve("Missing") is None


def test_trailing_md_is_stripped():
    v = v_with("/vault/A.md")
    assert v.resolve("A.md") == "/vault/A.md"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_vault_resolve.py -v`
Expected: FAIL — `AttributeError: 'VaultModel' object has no attribute 'resolve'`

- [ ] **Step 3: Add `resolve` to `notes/core/vault.py`**

Add as a `VaultModel` method:

```python
    def resolve(self, target):
        target = (target or "").strip()
        if target.endswith(".md"):
            target = target[:-3]
        if not target:
            return None
        cands = list(self._notes)

        def pick(matches):
            return min(matches, key=lambda p: (p.count("/"), p)) if matches else None

        exact = [p for p in cands if _stem(p) == target]
        if exact:
            return pick(exact)
        ci = [p for p in cands if _stem(p).lower() == target.lower()]
        if ci:
            return pick(ci)
        tl = target.lower()
        fq = [
            p for p in cands
            if os.path.splitext(p)[0].lower().replace(os.sep, "/").endswith(tl)
        ]
        return pick(fq)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_vault_resolve.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/core/vault.py tests/test_vault_resolve.py
git commit -m "vault: Obsidian-style resolve()"
```

---

### Task 9: vault — backlinks() and tags()

**Files:**
- Modify: `notes/core/vault.py`
- Create: `tests/test_vault_links_tags.py`

- [ ] **Step 1: Write the failing test** `tests/test_vault_links_tags.py`

```python
from notes.core.vault import NoteMeta, VaultModel


def test_backlinks_resolves_targets_to_paths():
    v = VaultModel()
    v.update_note(NoteMeta("/v/Index.md", "Index", links=["A", "B"]))
    v.update_note(NoteMeta("/v/A.md", "A", links=["B"]))
    v.update_note(NoteMeta("/v/B.md", "B", links=[]))
    assert v.backlinks("/v/B.md") == ["/v/A.md", "/v/Index.md"]
    assert v.backlinks("/v/A.md") == ["/v/Index.md"]
    assert v.backlinks("/v/Index.md") == []


def test_tags_aggregates_paths_sorted():
    v = VaultModel()
    v.update_note(NoteMeta("/v/a.md", "a", tags=["proj", "idea"]))
    v.update_note(NoteMeta("/v/b.md", "b", tags=["proj"]))
    assert v.tags() == {"idea": ["/v/a.md"], "proj": ["/v/a.md", "/v/b.md"]}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_vault_links_tags.py -v`
Expected: FAIL — methods undefined.

- [ ] **Step 3: Add `backlinks` and `tags` to `notes/core/vault.py`**

Add as `VaultModel` methods:

```python
    def backlinks(self, path):
        out = []
        for src, meta in self._notes.items():
            if src == path:
                continue
            if any(self.resolve(t) == path for t in meta.links):
                out.append(src)
        return sorted(out)

    def tags(self):
        result = {}
        for p, meta in self._notes.items():
            for t in meta.tags:
                result.setdefault(t, []).append(p)
        return {t: sorted(ps) for t, ps in sorted(result.items())}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/ -v`
Expected: PASS (whole suite)

- [ ] **Step 5: Commit**

```bash
git add notes/core/vault.py tests/test_vault_links_tags.py
git commit -m "vault: backlinks() and tags()"
```

---

### Task 10: fuzzy — rank()

**Files:**
- Create: `notes/core/fuzzy.py`
- Create: `tests/test_fuzzy.py`

- [ ] **Step 1: Write the failing test** `tests/test_fuzzy.py`

```python
from notes.core.fuzzy import rank


def test_non_subsequence_is_filtered_out():
    assert rank("xyz", ["alpha", "beta"]) == []


def test_consecutive_and_boundary_beats_scattered():
    out = rank("pl", ["a-plan", "peculiarly-late"])
    assert out[0] == "a-plan"


def test_empty_query_returns_all_stable():
    assert rank("", ["b", "a"]) == ["a", "b"]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_fuzzy.py -v`
Expected: FAIL — `ModuleNotFoundError: notes.core.fuzzy`

- [ ] **Step 3: Write `notes/core/fuzzy.py`**

```python
"""Pure fuzzy subsequence ranking. No gi imports."""


def _score(q, text):
    if not q:
        return 0
    score = 0
    ti = 0
    streak = 0
    for ch in q:
        idx = text.find(ch, ti)
        if idx == -1:
            return None
        if idx == ti and ti != 0:
            streak += 1
            score += 2 + streak
        else:
            streak = 0
            score += 1
        if idx == 0 or text[idx - 1] in " /-_":
            score += 3
        ti = idx + 1
    return score


def rank(query, candidates):
    q = query.lower()
    scored = []
    for c in candidates:
        s = _score(q, c.lower())
        if s is not None:
            scored.append((s, c))
    scored.sort(key=lambda t: (-t[0], len(t[1]), t[1]))
    return [c for _, c in scored]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_fuzzy.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/core/fuzzy.py tests/test_fuzzy.py
git commit -m "fuzzy: subsequence ranking"
```

---

### Task 11: config — JSON load/save

**Files:**
- Create: `notes/config.py`
- Create: `tests/test_config.py`

- [ ] **Step 1: Write the failing test** `tests/test_config.py`

```python
import notes.config as config


def test_load_returns_defaults_when_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "_PATH", str(tmp_path / "nope.json"))
    cfg = config.load()
    assert cfg["vault_path"] == ""
    assert cfg["daily_note_path_format"] == "Daily/%Y-%m-%d.md"
    assert cfg["new_note_location"] == "vault_root"


def test_save_then_load_roundtrip(tmp_path, monkeypatch):
    p = tmp_path / "sub" / "config.json"
    monkeypatch.setattr(config, "_DIR", str(p.parent))
    monkeypatch.setattr(config, "_PATH", str(p))
    config.save({"vault_path": "/notes", "extra": 1})
    cfg = config.load()
    assert cfg["vault_path"] == "/notes"
    assert cfg["daily_note_path_format"] == "Daily/%Y-%m-%d.md"  # default merged
    assert cfg["extra"] == 1


def test_corrupt_file_falls_back_to_defaults(tmp_path, monkeypatch):
    p = tmp_path / "config.json"
    p.write_text("{ not json")
    monkeypatch.setattr(config, "_PATH", str(p))
    assert config.load()["vault_path"] == ""
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL — `ModuleNotFoundError: notes.config`

- [ ] **Step 3: Write `notes/config.py`**

```python
"""Plugin configuration. JSON file, no gi imports."""
import json
import os

_DIR = os.path.expanduser("~/.config/gedit-notes")
_PATH = os.path.join(_DIR, "config.json")
_DEFAULTS = {
    "vault_path": "",
    "daily_note_path_format": "Daily/%Y-%m-%d.md",
    "new_note_location": "vault_root",
}


def load():
    cfg = dict(_DEFAULTS)
    try:
        with open(_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update(data)
    except (FileNotFoundError, ValueError, OSError):
        pass
    return cfg


def save(cfg):
    os.makedirs(_DIR, exist_ok=True)
    with open(_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add notes/config.py tests/test_config.py
git commit -m "config: JSON load/save with default merge"
```

---

### Task 12: IndexService — synchronous scan + model build

**Files:**
- Create: `notes/index/__init__.py`
- Create: `notes/index/service.py`
- Create: `tests/test_index_service.py`

`IndexService` imports only `GObject`/`Gio`/`GLib` (no `Gedit`/`Gtk`), so it is headless-testable. Tests exercise the synchronous `scan_sync()` entry point.

- [ ] **Step 1: Create empty package marker**

`notes/index/__init__.py`:

```python
```

(empty file)

- [ ] **Step 2: Write the failing test** `tests/test_index_service.py`

```python
from notes.index.service import IndexService


def test_scan_sync_builds_model_with_titles_links_tags(tmp_path):
    (tmp_path / "A.md").write_text("# Alpha\nlinks to [[B]] #proj\n")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "B.md").write_text("plain note, no h1\n")

    svc = IndexService(str(tmp_path))
    svc.scan_sync()

    assert sorted(svc.model.paths()) == sorted(
        [str(tmp_path / "A.md"), str(tmp_path / "sub" / "B.md")]
    )
    assert svc.model.resolve("B") == str(tmp_path / "sub" / "B.md")
    assert svc.model.backlinks(str(tmp_path / "sub" / "B.md")) == [
        str(tmp_path / "A.md")
    ]
    assert svc.model.tags() == {"proj": [str(tmp_path / "A.md")]}


def test_title_falls_back_to_filename(tmp_path):
    (tmp_path / "No Heading.md").write_text("body only\n")
    svc = IndexService(str(tmp_path))
    svc.scan_sync()
    titles = dict(svc.model.titles())
    assert titles[str(tmp_path / "No Heading.md")] == "No Heading"


def test_reindex_path_removes_deleted_file(tmp_path):
    f = tmp_path / "Gone.md"
    f.write_text("# Gone\n")
    svc = IndexService(str(tmp_path))
    svc.scan_sync()
    assert svc.model.paths() == [str(f)]
    f.unlink()
    svc.reindex_path(str(f))
    assert svc.model.paths() == []


def test_missing_vault_is_inert(tmp_path):
    svc = IndexService(str(tmp_path / "does-not-exist"))
    svc.scan_sync()  # must not raise
    assert svc.model.paths() == []
```

- [ ] **Step 3: Run test to verify it fails**

Run: `pytest tests/test_index_service.py -v`
Expected: FAIL — `ModuleNotFoundError: notes.index.service`

- [ ] **Step 4: Write `notes/index/service.py`**

```python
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
```

- [ ] **Step 5: Run test to verify it passes**

Run: `pytest tests/test_index_service.py -v`
Expected: PASS (all four tests)

- [ ] **Step 6: Run the full suite**

Run: `pytest tests/ -v`
Expected: PASS (entire suite green)

- [ ] **Step 7: Commit**

```bash
git add notes/index/__init__.py notes/index/service.py tests/test_index_service.py
git commit -m "index: IndexService with headless scan_sync, recursive watch"
```

---

### Task 13: Plugin skeleton — manifest + activatables + installer

No headless unit test is possible for these (they import `Gedit`/`Gtk`). They are validated by the manual gedit smoke checklist in Task 14.

**Files:**
- Create: `notes.plugin`
- Create: `notes/app.py`
- Create: `notes/window.py`
- Create: `notes/view.py`
- Create: `install.sh`

- [ ] **Step 1: Write `notes.plugin`**

```ini
[Plugin]
Loader=python3
Module=notes
Name=Notes (Obsidian-style)
Description=Wikilinks, backlinks, vault search and in-place Markdown reading
Authors=Alfred Mickautsch
Copyright=Copyright © 2026 Alfred Mickautsch
IAge=3
```

- [ ] **Step 2: Write `notes/app.py`**

```python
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
```

- [ ] **Step 3: Write `notes/window.py`**

```python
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
```

- [ ] **Step 4: Write `notes/view.py`**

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

- [ ] **Step 5: Write `install.sh`**

```bash
#!/usr/bin/env bash
set -euo pipefail
DEST="${HOME}/.local/share/gedit/plugins"
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "${DEST}"
ln -sfn "${SRC}/notes.plugin" "${DEST}/notes.plugin"
ln -sfn "${SRC}/notes" "${DEST}/notes"
echo "Linked notes plugin into ${DEST}"
```

- [ ] **Step 6: Make installer executable and run it**

Run:
```bash
chmod +x install.sh && ./install.sh
```
Expected: `Linked notes plugin into /home/alf/.local/share/gedit/plugins`

- [ ] **Step 7: Commit**

```bash
git add notes.plugin notes/app.py notes/window.py notes/view.py install.sh
git commit -m "Plugin skeleton: manifest, three activatables, installer"
```

---

### Task 14: Foundation verification (manual smoke + full suite)

**Files:** none (verification only)

- [ ] **Step 1: Run the full headless suite**

Run: `pytest tests/ -v`
Expected: PASS — every test green. If anything fails, STOP and fix before continuing.

- [ ] **Step 2: Create a throwaway test vault**

Run:
```bash
mkdir -p /tmp/notes-vault/sub
printf '# Index\nSee [[Page One]] and [[sub/Deep]] #demo\n' > /tmp/notes-vault/Index.md
printf '# Page One\nBack to nothing yet.\n' > "/tmp/notes-vault/Page One.md"
printf '# Deep\nNested note.\n' > /tmp/notes-vault/sub/Deep.md
mkdir -p ~/.config/gedit-notes
printf '{ "vault_path": "/tmp/notes-vault" }\n' > ~/.config/gedit-notes/config.json
```

- [ ] **Step 3: Manual gedit smoke check**

Do the following by hand and confirm each:

1. Launch gedit from a terminal: `gedit &` (terminal shows plugin load errors, if any).
2. Open **Preferences → Plugins**; confirm **"Notes (Obsidian-style)"** appears and can be enabled with no error dialog.
3. With it enabled, confirm gedit does **not** crash and the terminal shows no Python traceback from `notes`.
4. Open `/tmp/notes-vault/Index.md`, edit a word, and **save**; confirm no traceback in the terminal (this exercises `window.py` → `IndexService.reindex_path`).
5. Disable the plugin in Preferences; confirm clean unload (no traceback).

Record the result (pass/fail per item) in the commit message of Step 4.

- [ ] **Step 4: Tag the foundation milestone**

```bash
git commit --allow-empty -m "Foundation verified: full pytest suite green; gedit smoke checklist passed

Smoke results:
- plugin appears + enables: PASS
- no crash/traceback on enable: PASS
- save triggers reindex without error: PASS
- clean disable: PASS"
git tag foundation-complete
```

- [ ] **Step 5: Merge the foundation branch**

Use the superpowers:finishing-a-development-branch skill to integrate `feat/notes-foundation`.

---

## Self-Review

**1. Spec coverage (Plan 1 scope = spec build steps 1–3):**
- Pure core (`mdparse`/`vault`/`fuzzy`) + headless tests → Tasks 2–10 ✓
- `gi`-free guarantee for `core` (testing strategy §11) → Task 1 guarded `__init__` + `test_headless_import` ✓
- JSON config at `~/.config/gedit-notes/config.json` (spec §9) → Task 11 ✓
- Plugin skeleton loads in gedit (spec §3 layout, `Module=notes`) → Tasks 1, 13 ✓
- `IndexService` singleton: chunked scan, recursive `Gio.FileMonitor`, save-reparse, `vault-changed` (spec §5) → Tasks 12, 13 (`window.py` save wiring) ✓
- Missing/invalid vault stays inert, no crash (spec §6, §10) → Task 12 `test_missing_vault_is_inert`, Task 13 `app.py` ✓
- Character-offset discipline (spec §10) → Task 6 `parse_spans` offset test ✓
- Tier 2.5 engine, panels, daily notes → **deferred to Plans 2 & 3** (intentional, per scope split) ✓

**2. Placeholder scan:** No "TBD"/"add error handling"/"similar to Task N". Every code step shows complete code. The only non-code verification (Task 14) lists explicit, checkable manual items. ✓

**3. Type consistency:** `Span(kind,start,end,data)` used identically in Tasks 2–6 and consumed by `IndexService._index_file` in Task 12. `NoteMeta(path,title,links,tags,mtime)` defined in Task 7, constructed identically in Task 12. `VaultModel.resolve/backlinks/tags/paths/titles/update_note/remove_note` names consistent across Tasks 7–9 and 12. `IndexService.scan_sync/reindex_path/start/stop/model` consistent across Tasks 12–13. `config.load/save/_PATH/_DIR/_DEFAULTS` consistent across Tasks 11–13. ✓

**Known v1 simplifications (intentional, recorded in spec):** heading lines are a single span (no inline parse within heading text); bold/italic use `**`/`*`/`_` only; escape handling is backslash-parity on the construct's first character. These match the spec's pragmatic-parser intent and the tests assert exactly this behavior.
