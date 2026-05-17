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
    """text + set[int] active line numbers -> list[Deco]."""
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
