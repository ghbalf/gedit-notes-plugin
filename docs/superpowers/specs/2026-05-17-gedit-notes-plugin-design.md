# gedit Notes Plugin — Design Spec

- **Date:** 2026-05-17
- **Status:** Approved design, pending spec review
- **Goal:** A gedit plugin that replaces Obsidian for the author's personal notes:
  wikilinks, backlinks, vault search/quick-switch, tags, and an in-place
  ("Live Preview"-style) Markdown reading experience.

## 1. Target Environment (verified)

- gedit **46.2**, GTK **3**, libgedit-gtksourceview fork — typelib
  `GtkSource-300`.
- Plugins loaded via libpeas Python3 loader; `devhelp.py` / `markdown_preview`
  are working Python precedents.
- Gedit typelib present at the private path
  `/usr/lib/x86_64-linux-gnu/gedit/girepository-1.0/Gedit-3.0.typelib`
  (only on GI search path inside gedit's embedded interpreter, **not** in a
  standalone `python3`).
- Stock `markdown_preview` plugin exists and is **panel-based, read-only,
  WebKit** — it does not satisfy the in-place reading requirement and is not
  modified by this project. It remains available as the fallback (see §10).

**Consequence:** plugin code that imports `Gedit`/`Gtk` cannot be unit-tested
outside gedit. All testable logic must live in a `gi`-free core.

## 2. Scope

### In v1
- Folder-as-vault (single configured directory tree of `.md` files).
- `[[wikilink]]`: autocomplete on `[[`, Ctrl-click to follow, auto-create
  the target note if missing, optional `#heading` jump.
- Backlinks panel ("what links here") + heading outline for the active note.
- Quick-switcher (fuzzy note-title match) and full-text search.
- `#tag` recognition + a tag filter in the panel.
- **Tier 2.5 in-place reading:** heading scale/weight, bold/italic, inline
  code, styled links/tags, markup characters hidden **except on the line
  containing the cursor**, inline images via child anchors.
- "New daily note" command.

### Deferred (explicitly out of v1, recorded for later specs)
- Graph view.
- Transclusion / content embeds (`![[note]]` rendering note *content*; the
  *link* form is parsed and navigable in v1, content embedding is not).
- Frontmatter / aliases.
- Tables & callouts fidelity in reading mode.
- Multi-vault.

### Non-goals
- No WYSIWYG editing of a *rendered* (HTML/WebKit) surface (Tier 3 — rejected
  as a multi-year rich-text-editor problem).
- No modification of the stock `markdown_preview` plugin.

## 3. Architecture

Approach **B**: pure core + singleton index + thin libpeas activatables.

Three libpeas scopes map onto the feature:

| Scope | Class | Responsibility |
|---|---|---|
| `Gedit.AppActivatable` | `NotesAppActivatable` | Own `IndexService` for the configured vault; register `notes.open-vault`, `notes.new-daily-note` actions + accelerators. |
| `Gedit.WindowActivatable` | `NotesWindowActivatable` | Side-panel UI: backlinks + outline; quick-switch / full-text search. |
| `Gedit.ViewActivatable` | `NotesViewActivatable` | Tier 2.5 decoration engine, `[[` completion provider, Ctrl-click navigation — only for Markdown buffers under the vault root. |

### Package layout
```
notes.plugin                 # manifest: Loader=python3, Module=notes
notes/
  __init__.py                # exports the three *Activatable classes (gedit entry point)
  app.py
  window.py
  view.py
  index/
    service.py               # IndexService (Gio.FileMonitor + on-save reparse)
  core/                      # NO gi imports
    mdparse.py
    vault.py
    fuzzy.py
  config.py                  # JSON config load/save (~/.config/gedit-notes/config.json)
tests/                       # pytest, imports only notes.core.*
install.sh                   # symlink notes.plugin + notes/ into ~/.local/share/gedit/plugins/
docs/superpowers/specs/      # this document
```

`notes/__init__.py` is gedit's only entry point: it must export the GObject
`*Activatable` subclasses libpeas discovers for the package named by
`Module=notes`.

## 4. `notes/core/` — pure logic (no `gi`)

### `mdparse.py`
- `parse_spans(text) -> list[Span]`, `Span = (kind, start, end, data)`.
  Kinds: `heading(level)`, `bold`, `italic`, `code_inline`, `code_fence`,
  `wikilink(target, alias, heading)`, `embed(target)`, `tag(name)`,
  `image(src, alt)`.
- `parse_line_spans(line_text, line_start_offset, fence_state) -> (spans,
  next_fence_state)` for incremental single-line re-parsing.
- A per-buffer fence-state cache (`line_index -> in_fence: bool`) lets a
  one-line edit re-decorate without rescanning the whole file; on edit, fence
  state is propagated forward only until parity restabilizes.
- All offsets are **character** offsets (matches `GtkTextIter`).
- Total: never raises on malformed input; worst case is "no span".
- Edge cases covered by tests: `[[a|b]]`, `[[a#h]]`, escaped `\[`, nested
  emphasis, `#tag` vs `#` heading vs `#` inside fenced code, CJK/emoji
  offsets.

### `vault.py`
- `VaultModel`: `notes: dict[path, NoteMeta]`; `NoteMeta` = title, outgoing
  links, tags, mtime.
- `resolve(target) -> path | None`: Obsidian-style — basename match,
  case-insensitive fallback, folder-qualified `folder/note`, shortest-path
  tiebreak.
- `backlinks(path) -> list[(src_path, context_line)]`.
- `tags() -> dict[tag, list[path]]`.
- `update_note(path, parsed)` / `remove_note(path)` — incremental graph
  maintenance.
- Pure: consumes parsed data + paths; filesystem reads belong to the adapter.

### `fuzzy.py`
- `rank(query, candidates) -> ordered list`: subsequence match with
  consecutive-run, word-boundary, and path-depth scoring.

## 5. `notes/index/service.py` — singleton

- `IndexService(GObject.Object)`, one per vault, owned by
  `NotesAppActivatable`.
- Initial scan walks the vault for `*.md`, reads + `mdparse.parse_spans`,
  populates `VaultModel`. The scan is chunked via `GLib.idle_add` so a large
  vault never blocks the UI.
- `Gio.FileMonitor` over the vault tree → external create/modify/delete
  reparses the affected file and updates the model.
- gedit document `saved` → reparse that file.
- Emits `vault-changed` (coalesced/debounced against FileMonitor storms such
  as `git checkout` or cloud-sync).

## 6. `NotesAppActivatable`

- `app = GObject.Property(type=Gedit.App)`.
- `do_activate`: load config (`config.py`); construct `IndexService` for the
  configured vault; register actions/accelerators.
- If no vault is configured or it is unreadable: plugin stays inert and a
  later UI affordance offers vault selection (see §9). Never crashes gedit.

## 7. `NotesWindowActivatable`

- `window = GObject.Property(type=Gedit.Window)`.
- Builds a side-panel stack added via `window.get_side_panel().add_titled`:
  - **Backlinks + Outline**: backlinks for the active document (source note +
    context line; activating opens at that line) and a heading outline.
  - **Search / Switch**: an entry. `name:`-style/empty query → fuzzy
    quick-switch over titles; otherwise full-text search.
- Full-text search uses `ripgrep` if found on `PATH`, else a pure-Python
  `os.walk` + scan. ripgrep is an **optional** accelerator, never a hard
  dependency.
- Refreshes on `IndexService::vault-changed` and on active-tab change.

## 8. `NotesViewActivatable` — Tier 2.5 engine

- `view = GObject.Property(type=Gedit.View)`; buffer via
  `view.get_buffer()`.
- Activates only when the document language is Markdown **and** its path is
  under the vault root; otherwise a no-op.
- **Tag table** (created once per buffer): `h1`–`h6` (scale + weight),
  `bold`, `italic`, `code`, `link`, `tag`, `hidden` (`invisible=True`),
  `image-anchor`. Our tags are applied at **higher priority than gedit's
  syntax highlighter** so they win visually without disabling its highlighting
  (fenced code stays syntax-colored).
- **Strictly incremental decoration:**
  - buffer `changed` → re-decorate only the changed line(s) plus forward
    fence-state fixup.
  - `notify::cursor-position` → re-evaluate hide/reveal only for the line the
    cursor *left* and the line it *entered*.
  - ~40 ms `GLib.timeout_add` debounce coalesces bursts.
- **Reveal-on-active-line:** markup characters carry the `hidden` tag unless
  the cursor is on that line; for a multi-line selection, every line the
  selection touches is revealed. Because decoration is applied to the real
  source buffer, editing always works in the same view — this is what makes
  Tier 2.5 satisfy "continue editing in whichever view."
- **Inline images:** `GtkTextChildAnchor` + `Gtk.Image`, lazy, cached by
  `(path, mtime)`, dimension-capped; missing file → styled placeholder text
  (no exception).
- **`[[` autocomplete:** a `GtkSource.CompletionProvider` fed by
  `IndexService`; accepting inserts `[[Title]]`.
- **Ctrl-click navigation:** click inside a `wikilink` span → `resolve()`;
  if unresolved, create the note (location per config), open it, scroll to an
  optional `#heading`.
- `do_deactivate` fully reverses tags, anchors, signal handlers, and the
  completion provider so unloading/closing leaves the buffer pristine.

## 9. Configuration

- Plain JSON at `~/.config/gedit-notes/config.json` (chosen over `GSettings`
  to avoid shipping/compiling a schema).
- Keys: `vault_path` (string), `daily_note_path_format` (default
  `Daily/%Y-%m-%d.md`, `strftime`), `new_note_location` (`vault_root` |
  `same_dir`, default `vault_root`).
- Missing/invalid config → plugin inert + an actionable gedit infobar with a
  "Choose vault…" action; never crashes gedit.

## 10. Error Handling

- Missing/unreadable vault → inert plugin + infobar, no crash.
- Parser is total; a per-span failure yields no decoration, never an
  exception into a GTK signal handler (a raising handler can wedge the UI).
- Decoration work is wrapped per-line; failures are logged via gedit debug.
- FileMonitor storms are coalesced + debounced.
- Character-offset discipline end-to-end to avoid byte/char mismatch bugs
  with `**`, emoji, CJK.

## 11. Testing Strategy

- **Headless pytest** over `notes.core.*` only (no `gi`): `mdparse` span
  tables and fence state, `vault` resolver + backlink graph, `fuzzy`
  ranking. Run the full suite before every commit. For bug fixes, write a
  failing regression test first, then fix (per project conventions).
- Glue layers (`app`/`window`/`view`/`index`) are intentionally thin and
  validated by a **written manual gedit smoke checklist** (open vault; type
  `[[` and accept a completion; Ctrl-click follows + auto-creates; backlinks
  list populates and navigates; reveal-on-cursor toggles correctly; image
  renders and a missing image shows a placeholder; deactivate leaves the
  buffer pristine), because `Gedit` cannot be imported headless.
- An `Xvfb` + real-gedit integration harness is possible but out of v1 scope.

## 12. Risks & Fallbacks

- **GtkSource-300 is gedit's private fork** — behavior vs upstream is the
  primary unknown. *Mitigation:* the first build step is a decoration spike
  against the real buffer. If in-place decoration proves unworkable, the
  named fallback is **Tier 1** (rely on the stock panel `markdown_preview`),
  with the linking/vault/search core still delivered.
- **Per-keystroke performance** — mitigated by the strictly incremental +
  debounced design. Only a profiled, marshalling-bound hot path justifies a
  small native (C) helper; not bought upfront.
- **Inline images heavy in GtkTextView** — lazy load, cache, dimension cap.

## 13. Build Order (for the implementation plan)

1. `notes/core/` + headless tests (parser, vault, fuzzy).
2. Plugin skeleton (`notes.plugin`, `__init__.py`, three no-op
   activatables) + `install.sh`; verify it loads in gedit.
3. `IndexService` + config; verify model builds for a real vault.
4. **Decoration spike** (headings + bold + hidden-on-non-cursor-line) — the
   risk gate; decide continue vs Tier-1 fallback here.
5. Full Tier 2.5 engine (links, tags, images, completion, Ctrl-click).
6. Window panel (backlinks/outline, search/switch).
7. Daily-note command; polish; manual smoke checklist pass.
